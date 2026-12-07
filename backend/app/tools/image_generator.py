"""Outil de generation d'images multi-fournisseurs (Photo IA + Composition Magazine, Editorial Pillow, DALL-E 3, Imagen)."""
import base64
import io
import textwrap
import urllib.parse
import uuid
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from app.config import settings


def resolve_dimensions(platform: str, post_format: str) -> tuple[str, int, int]:
    """Adapte le ratio et les dimensions pixels a la plateforme et au format."""
    plat = (platform or "instagram").strip().lower()
    fmt = (post_format or "image").strip().lower()

    if fmt in {"story", "reel"}:
        return ("9:16", 1080, 1920)
    if plat == "instagram" and fmt == "carrousel":
        return ("4:5", 1080, 1350)
    if plat == "facebook" and fmt in {"lien", "link"}:
        return ("1.91:1", 1200, 630)
    return ("1:1", 1080, 1080)


def _hex_to_rgb(hex_color: str, default: tuple[int, int, int]) -> tuple[int, int, int]:
    val = (hex_color or "").strip().lstrip("#")
    if len(val) == 6:
        try:
            return (int(val[0:2], 16), int(val[2:4], 16), int(val[4:6], 16))
        except ValueError:
            return default
    return default


def _mix(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))  # type: ignore[return-value]


def _luminance(rgb: tuple[int, int, int]) -> float:
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]


def _load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        ("Montserrat-Bold.ttf", "segoeuib.ttf", "calibrib.ttf", "arialbd.ttf")
        if bold
        else ("Montserrat-Regular.ttf", "segoeui.ttf", "calibri.ttf", "arial.ttf", "DejaVuSans.ttf")
    )
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def compose_magazine_overlay(
    bg_image: Image.Image,
    *,
    width: int,
    height: int,
    brand_name: str,
    title: str,
    cta: str = "",
    pillar: str = "",
    colors: list[str] | None = None,
    trim_bottom_pct: float = 0.06,
) -> Image.Image:
    """Transforme une photo brute en visuel social media type magazine / agence."""
    colors = colors or []
    primary = _hex_to_rgb(colors[0] if colors else "", (16, 185, 129))

    # Rogner le bas (ex. 6% pour retirer tout watermark) puis recadrer exactement au format cible
    bw, bh = bg_image.size
    if trim_bottom_pct > 0 and bh > 200:
        bg_image = bg_image.crop((0, 0, bw, int(bh * (1.0 - trim_bottom_pct))))

    canvas = ImageOps.fit(bg_image.convert("RGBA"), (width, height), method=Image.Resampling.LANCZOS)

    # Scrim degrade sombre progressif sur le bas (42%) et le haut (14%) pour garantir la lisibilite
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    strip = Image.new("RGBA", (1, height), (0, 0, 0, 0))
    for y in range(height):
        rel = y / max(1, height - 1)
        alpha = 0
        if rel < 0.14:
            alpha = int(110 * (1.0 - rel / 0.14))
        elif rel > 0.52:
            t = (rel - 0.52) / 0.48
            alpha = int(215 * (t ** 1.35))
        strip.putpixel((0, y), (10, 14, 24, alpha))
    overlay.paste(strip.resize((width, height), Image.Resampling.BILINEAR), (0, 0))
    canvas = Image.alpha_composite(canvas, overlay)

    draw = ImageDraw.Draw(canvas)
    margin = int(width * 0.065)

    f_brand = _load_font(max(18, int(width * 0.025)), bold=True)
    f_pill = _load_font(max(15, int(width * 0.020)), bold=True)
    f_title = _load_font(max(30, int(width * 0.048)), bold=True)
    f_cta = _load_font(max(18, int(width * 0.024)), bold=True)

    # Badge marque translucide en haut a gauche
    brand_txt = (brand_name or "BRAND").upper()[:26]
    b_tb = draw.textbbox((0, 0), brand_txt, font=f_brand)
    b_w = (b_tb[2] - b_tb[0]) + 44
    draw.rounded_rectangle(
        [margin, margin, margin + b_w, margin + 44],
        radius=22,
        fill=(15, 23, 42, 165),
        outline=(255, 255, 255, 90),
        width=2,
    )
    draw.text((margin + 22, margin + 10), brand_txt, fill=(255, 255, 255, 255), font=f_brand)

    # Pastille pilier en haut a droite si present
    if pillar:
        p_txt = pillar.upper()[:20]
        p_tb = draw.textbbox((0, 0), p_txt, font=f_pill)
        p_w = (p_tb[2] - p_tb[0]) + 34
        draw.rounded_rectangle(
            [width - margin - p_w, margin, width - margin, margin + 40],
            radius=20,
            fill=(*primary, 225),
        )
        fg = (255, 255, 255, 255) if _luminance(primary) < 165 else (15, 23, 42, 255)
        draw.text((width - margin - p_w + 17, margin + 9), p_txt, fill=fg, font=f_pill)

    # Titre editorial en bas sur le scrim sombre
    wrapped_title = textwrap.fill((title or "").strip(), width=24 if width <= 1100 else 30)
    cta_label = (cta or "").strip()[:32]
    bottom_cursor = height - margin

    if cta_label:
        c_tb = draw.textbbox((0, 0), cta_label, font=f_cta)
        c_w = min(width - 2 * margin, (c_tb[2] - c_tb[0]) + 48)
        cta_y = bottom_cursor - 48
        fg = (255, 255, 255, 255) if _luminance(primary) < 165 else (15, 23, 42, 255)
        draw.rounded_rectangle([margin, cta_y, margin + c_w, cta_y + 48], radius=24, fill=(*primary, 245))
        draw.text((margin + 24, cta_y + 11), cta_label, fill=fg, font=f_cta)
        bottom_cursor = cta_y - 22

    if wrapped_title:
        t_tb = draw.multiline_textbbox((0, 0), wrapped_title, font=f_title, spacing=10)
        t_h = t_tb[3] - t_tb[1]
        title_y = bottom_cursor - t_h
        draw.multiline_text(
            (margin, title_y),
            wrapped_title,
            fill=(255, 255, 255, 255),
            font=f_title,
            spacing=10,
        )

    return canvas.convert("RGB")


def generate_local_branded_image(
    *,
    tenant_id: str,
    title: str,
    hook: str = "",
    cta: str = "",
    pillar: str = "",
    brand_name: str = "Brand",
    colors: list[str] | None = None,
    platform: str = "instagram",
    aspect_ratio: str = "1:1",
    width: int = 1080,
    height: int = 1080,
) -> Path:
    """Genere un visuel editorial local (repli hors-ligne)."""
    colors = colors or []
    primary = _hex_to_rgb(colors[0] if len(colors) > 0 else "", (45, 106, 79))
    secondary = _hex_to_rgb(colors[1] if len(colors) > 1 else "", (216, 243, 220))
    accent_dark = _mix(primary, (15, 23, 42), 0.35)
    bg_light = _mix(secondary, (255, 255, 255), 0.55)
    bg_warm = _mix(primary, (255, 255, 255), 0.85)

    base = Image.new("RGBA", (width, height))
    grad_strip = Image.new("RGBA", (1, height))
    for y in range(height):
        t = y / max(1, height - 1)
        grad_strip.putpixel((0, y), (*_mix(bg_light, bg_warm, t), 255))
    base.paste(grad_strip.resize((width, height), Image.Resampling.BILINEAR), (0, 0))

    deco = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d_draw = ImageDraw.Draw(deco)
    d_draw.ellipse([int(width * 0.62), -int(height * 0.12), int(width * 1.18), int(height * 0.44)], fill=(*primary, 42))
    d_draw.ellipse([-int(width * 0.18), int(height * 0.65), int(width * 0.45), int(height * 1.18)], fill=(*secondary, 130))
    for gx in range(int(width * 0.74), int(width * 0.92), 26):
        for gy in range(int(height * 0.06), int(height * 0.18), 26):
            d_draw.ellipse([gx, gy, gx + 5, gy + 5], fill=(*primary, 65))
    base = Image.alpha_composite(base, deco)

    margin_x = int(width * 0.08)
    card_top = int(height * 0.14)
    card_bottom = int(height * 0.87)
    card_box = [margin_x, card_top, width - margin_x, card_bottom]

    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [card_box[0] + 4, card_box[1] + 18, card_box[2] + 4, card_box[3] + 18],
        radius=36,
        fill=(15, 23, 42, 34),
    )
    base = Image.alpha_composite(base, shadow.filter(ImageFilter.GaussianBlur(radius=22)))

    card_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    c_draw = ImageDraw.Draw(card_layer)
    c_draw.rounded_rectangle(card_box, radius=36, fill=(255, 255, 255, 245), outline=(*primary, 55), width=3)
    c_draw.rounded_rectangle([card_box[0] + 32, card_box[1] + 18, card_box[0] + 140, card_box[1] + 24], radius=3, fill=(*primary, 255))
    base = Image.alpha_composite(base, card_layer)

    draw = ImageDraw.Draw(base)
    f_brand = _load_font(max(22, int(width * 0.028)), bold=True)
    f_pill = _load_font(max(18, int(width * 0.022)), bold=True)
    f_title = _load_font(max(36, int(width * 0.052)), bold=True)
    f_hook = _load_font(max(22, int(width * 0.029)), bold=False)
    f_cta = _load_font(max(20, int(width * 0.025)), bold=True)
    f_small = _load_font(max(16, int(width * 0.018)), bold=False)

    draw.ellipse([margin_x, int(height * 0.055), margin_x + 42, int(height * 0.055) + 42], fill=primary)
    draw.text((margin_x + 13, int(height * 0.055) + 7), (brand_name or "B")[0].upper(), fill=(255, 255, 255), font=f_pill)
    draw.text((margin_x + 56, int(height * 0.055) + 6), (brand_name or "Brand").upper(), fill=accent_dark, font=f_brand)
    draw.text((width - margin_x, int(height * 0.062)), f"{platform.upper()} · {aspect_ratio}", fill=primary, font=f_small, anchor="ra")

    inner_x = card_box[0] + int(width * 0.06)
    inner_w = (card_box[2] - card_box[0]) - int(width * 0.12)
    cursor_y = card_box[1] + int(height * 0.065)

    pill_label = (pillar or platform or "EDITION").upper()
    pill_tb = draw.textbbox((0, 0), pill_label, font=f_pill)
    pill_w = min(inner_w, (pill_tb[2] - pill_tb[0]) + 48)
    draw.rounded_rectangle([inner_x, cursor_y, inner_x + pill_w, cursor_y + 44], radius=22, fill=_mix(primary, (255, 255, 255), 0.86))
    draw.text((inner_x + 24, cursor_y + 10), pill_label, fill=primary, font=f_pill)
    cursor_y += 74

    wrapped_title = textwrap.fill((title or "Nouvelle publication").strip(), width=22 if width <= 1100 else 28)
    draw.multiline_text((inner_x, cursor_y), wrapped_title, fill=(15, 23, 42), font=f_title, spacing=14)
    title_bbox = draw.multiline_textbbox((inner_x, cursor_y), wrapped_title, font=f_title, spacing=14)
    cursor_y = title_bbox[3] + 32

    draw.rounded_rectangle([inner_x, cursor_y, inner_x + 96, cursor_y + 6], radius=3, fill=primary)
    cursor_y += 32

    if hook:
        hook_text = textwrap.fill(hook.strip(), width=34)
        hook_bbox = draw.multiline_textbbox((inner_x + 24, cursor_y), hook_text, font=f_hook, spacing=10)
        if min(card_bottom - 130, hook_bbox[3] + 6) > cursor_y + 16:
            draw.rounded_rectangle([inner_x, cursor_y, inner_x + 6, min(card_bottom - 130, hook_bbox[3] + 6)], radius=3, fill=primary)
            draw.multiline_text((inner_x + 24, cursor_y), hook_text, fill=(71, 85, 105), font=f_hook, spacing=10)

    cta_y = card_bottom - 94
    cta_label = (cta or "Decouvrir maintenant").strip()[:34]
    cta_tb = draw.textbbox((0, 0), cta_label, font=f_cta)
    cta_w = min(int(inner_w * 0.78), (cta_tb[2] - cta_tb[0]) + 56)
    cta_fg = (255, 255, 255) if _luminance(primary) < 165 else (15, 23, 42)
    draw.rounded_rectangle([inner_x, cta_y, inner_x + cta_w, cta_y + 54], radius=27, fill=primary)
    draw.text((inner_x + 28, cta_y + 13), cta_label, fill=cta_fg, font=f_cta)

    swatch_x = card_box[2] - 48
    for idx, col in enumerate((colors or ["#2D6A4F", "#D8F3DC"])[:3]):
        c_rgb = _hex_to_rgb(col, primary)
        sx = swatch_x - idx * 34
        draw.ellipse([sx - 24, cta_y + 14, sx, cta_y + 38], fill=c_rgb, outline=(226, 232, 240), width=2)

    out_dir = Path(settings.media_dir) / (tenant_id or "default")
    out_dir.mkdir(parents=True, exist_ok=True)
    file_path = out_dir / f"{uuid.uuid4().hex}.png"
    base.convert("RGB").save(file_path, format="PNG", quality=95)
    return file_path


def fetch_pollinations_raw_image(prompt: str, width: int, height: int, seed: int | None = None) -> Image.Image:
    """Telecharge une image IA generee par Pollinations.ai (modele flux, sans cle API)."""
    clean_prompt = urllib.parse.quote(prompt[:320])
    scale = min(1.0, 768.0 / max(width, height))
    w = max(512, int((width * scale) // 8) * 8)
    h = max(512, int((height * scale) // 8) * 8)
    seed_param = f"&seed={seed}" if seed is not None else ""
    url = f"https://image.pollinations.ai/prompt/{clean_prompt}?width={w}&height={h}&model=flux&nologo=true{seed_param}"
    response = httpx.get(url, timeout=45, follow_redirects=True)
    response.raise_for_status()
    if len(response.content) < 1500:
        raise RuntimeError("Reponse image Pollinations invalide")
    return Image.open(io.BytesIO(response.content)).convert("RGB")


def generate_pollinations_image(
    prompt: str,
    tenant_id: str,
    width: int,
    height: int,
    *,
    brand_name: str = "Brand",
    title: str = "",
    cta: str = "",
    pillar: str = "",
    colors: list[str] | None = None,
) -> Path:
    """Genere une vraie photo IA Pollinations.ai + composition magazine de marque."""
    raw_img = fetch_pollinations_raw_image(prompt, width, height)
    composed = compose_magazine_overlay(
        raw_img,
        width=width,
        height=height,
        brand_name=brand_name,
        title=title,
        cta=cta,
        pillar=pillar,
        colors=colors,
        trim_bottom_pct=0.06,
    )
    return _save_composed_png(composed, tenant_id)


def _save_composed_png(img: Image.Image, tenant_id: str) -> Path:
    out_dir = Path(settings.media_dir) / (tenant_id or "default")
    out_dir.mkdir(parents=True, exist_ok=True)
    file_path = out_dir / f"{uuid.uuid4().hex}.png"
    img.save(file_path, format="PNG", quality=95)
    return file_path


def generate_openai_image(
    prompt: str,
    tenant_id: str,
    aspect_ratio: str,
    *,
    width: int = 1080,
    height: int = 1080,
    brand_name: str = "Brand",
    title: str = "",
    cta: str = "",
    pillar: str = "",
    colors: list[str] | None = None,
) -> Path:
    """Genere une image via OpenAI Images API (dall-e-3) + composition magazine."""
    api_key = settings.image_api_key or settings.llm_api_key
    if not api_key:
        raise RuntimeError("IMAGE_API_KEY / LLM_API_KEY manquant pour la generation d'image OpenAI")

    size = "1024x1024"
    if aspect_ratio in {"4:5", "9:16"}:
        size = "1024x1792"
    elif aspect_ratio == "1.91:1":
        size = "1792x1024"

    response = httpx.post(
        "https://api.openai.com/v1/images/generations",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": "dall-e-3",
            "prompt": prompt,
            "size": size,
            "response_format": "b64_json",
        },
        timeout=90,
    )
    response.raise_for_status()
    raw = base64.b64decode(response.json()["data"][0]["b64_json"])
    raw_img = Image.open(io.BytesIO(raw)).convert("RGB")
    composed = compose_magazine_overlay(
        raw_img,
        width=width,
        height=height,
        brand_name=brand_name,
        title=title,
        cta=cta,
        pillar=pillar,
        colors=colors,
        trim_bottom_pct=0.0,
    )

    return _save_composed_png(composed, tenant_id)


def generate_gemini_imagen(
    prompt: str,
    tenant_id: str,
    aspect_ratio: str,
    *,
    width: int = 1080,
    height: int = 1080,
    brand_name: str = "Brand",
    title: str = "",
    cta: str = "",
    pillar: str = "",
    colors: list[str] | None = None,
) -> Path:
    """Genere une image via Google Gemini Imagen 3 + composition magazine."""
    api_key = settings.image_api_key or settings.llm_api_key
    if not api_key:
        raise RuntimeError("IMAGE_API_KEY / LLM_API_KEY manquant pour Google Imagen")

    ratio = aspect_ratio if aspect_ratio in {"1:1", "3:4", "4:3", "9:16", "16:9"} else "1:1"
    if aspect_ratio == "4:5":
        ratio = "3:4"

    response = httpx.post(
        "https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-002:predict",
        headers={"x-goog-api-key": api_key},
        json={
            "instances": [{"prompt": prompt}],
            "parameters": {"sampleCount": 1, "aspectRatio": ratio},
        },
        timeout=90,
    )
    response.raise_for_status()
    raw = base64.b64decode(response.json()["predictions"][0]["bytesBase64Encoded"])
    raw_img = Image.open(io.BytesIO(raw)).convert("RGB")
    composed = compose_magazine_overlay(
        raw_img,
        width=width,
        height=height,
        brand_name=brand_name,
        title=title,
        cta=cta,
        pillar=pillar,
        colors=colors,
        trim_bottom_pct=0.0,
    )

    out_dir = Path(settings.media_dir) / (tenant_id or "default")
    out_dir.mkdir(parents=True, exist_ok=True)
    file_path = out_dir / f"{uuid.uuid4().hex}.png"
    composed.save(file_path, format="PNG", quality=95)
    return file_path


def fetch_together_raw_image(prompt: str, width: int, height: int) -> Image.Image:
    """Genere une image IA FLUX.1-schnell-Free via Together AI (https://api.together.xyz)."""
    token = (settings.together_api_key or "").strip()
    if not token:
        raise RuntimeError("TOGETHER_API_KEY manquant dans .env pour Together AI FLUX.1")

    model = settings.together_image_model or "black-forest-labs/FLUX.1-schnell-Free"
    scale = min(1.0, 1024.0 / max(width, height))
    w = max(512, int((width * scale) // 16) * 16)
    h = max(512, int((height * scale) // 16) * 16)

    resp = httpx.post(
        "https://api.together.xyz/v1/images/generations",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={
            "model": model,
            "prompt": prompt[:800],
            "width": w,
            "height": h,
            "steps": 4,
            "n": 1,
            "response_format": "b64_json",
        },
        timeout=90,
    )
    resp.raise_for_status()
    data = resp.json()["data"][0]
    if data.get("b64_json"):
        raw = base64.b64decode(data["b64_json"])
        return Image.open(io.BytesIO(raw)).convert("RGB")
    if data.get("url"):
        dl = httpx.get(data["url"], timeout=45, follow_redirects=True)
        dl.raise_for_status()
        return Image.open(io.BytesIO(dl.content)).convert("RGB")
    raise RuntimeError("Reponse Together AI sans image")


def generate_together_image(
    prompt: str,
    tenant_id: str,
    width: int,
    height: int,
    *,
    brand_name: str = "Brand",
    title: str = "",
    cta: str = "",
    pillar: str = "",
    colors: list[str] | None = None,
) -> Path:
    """Genere une image FLUX.1-schnell-Free via Together AI + composition magazine."""
    raw_img = fetch_together_raw_image(prompt, width, height)
    composed = compose_magazine_overlay(
        raw_img,
        width=width,
        height=height,
        brand_name=brand_name,
        title=title,
        cta=cta,
        pillar=pillar,
        colors=colors,
        trim_bottom_pct=0.0,
    )
    return _save_composed_png(composed, tenant_id)


def _fal_image_size(aspect_ratio: str) -> str | dict:
    mapping = {
        "1:1": "square_hd",
        "4:5": "portrait_4_3",
        "9:16": "portrait_16_9",
        "1.91:1": "landscape_16_9",
    }
    return mapping.get(aspect_ratio, "square_hd")


def fetch_fal_raw_image_and_url(prompt: str, aspect_ratio: str) -> tuple[Image.Image, str]:
    """Genere une image studio via fal.ai (FLUX.1.1 Pro) et retourne (PIL.Image, image_url)."""
    key = (settings.fal_api_key or "").strip()
    if not key:
        raise RuntimeError("FAL_API_KEY manquant dans .env pour fal.ai PRO")

    model = (settings.fal_image_model or "fal-ai/flux-pro/v1.1").strip("/")
    resp = httpx.post(
        f"https://fal.run/{model}",
        headers={"Authorization": f"Key {key}", "Content-Type": "application/json"},
        json={
            "prompt": prompt[:900],
            "image_size": _fal_image_size(aspect_ratio),
            "safety_tolerance": "2",
        },
        timeout=90,
    )
    resp.raise_for_status()
    data = resp.json()
    img_url = (data.get("images") or [{}])[0].get("url") or ""
    if not img_url:
        raise RuntimeError("Reponse fal.ai sans URL d'image")

    dl = httpx.get(img_url, timeout=45, follow_redirects=True)
    dl.raise_for_status()
    return Image.open(io.BytesIO(dl.content)).convert("RGB"), img_url


def generate_fal_image(
    prompt: str,
    tenant_id: str,
    aspect_ratio: str,
    *,
    width: int = 1080,
    height: int = 1080,
    brand_name: str = "Brand",
    title: str = "",
    cta: str = "",
    pillar: str = "",
    colors: list[str] | None = None,
) -> Path:
    """Genere une image PRO via fal.ai (FLUX.1.1 Pro) + composition magazine."""
    raw_img, _ = fetch_fal_raw_image_and_url(prompt, aspect_ratio)
    composed = compose_magazine_overlay(
        raw_img,
        width=width,
        height=height,
        brand_name=brand_name,
        title=title,
        cta=cta,
        pillar=pillar,
        colors=colors,
        trim_bottom_pct=0.0,
    )
    out_dir = Path(settings.media_dir) / (tenant_id or "default")
    out_dir.mkdir(parents=True, exist_ok=True)
    file_path = out_dir / f"{uuid.uuid4().hex}.png"
    composed.save(file_path, format="PNG", quality=95)
    return file_path
