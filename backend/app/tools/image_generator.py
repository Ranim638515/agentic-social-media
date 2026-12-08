"""Outil de generation d'images multi-fournisseurs (Photo IA + Composition Magazine, Editorial Studio, DALL-E 3, Imagen)."""
import base64
import io
import random
import re
import textwrap
import time
import urllib.parse
import uuid
from pathlib import Path

import httpx
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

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


def _smart_truncate(text: str, max_chars: int) -> str:
    """Tronque proprement aux frontieres de mots sans jamais couper un mot en deux."""
    clean = " ".join((text or "").strip().split())
    if len(clean) <= max_chars:
        return clean
    cut = clean[: max_chars + 1].rsplit(" ", 1)[0].rstrip(" ,;:-—–")
    return cut if len(cut) >= max(8, max_chars // 2) else clean[:max_chars].rstrip(" ,;:-—–")


def _load_font(size: int, bold: bool = False, serif: bool = False) -> ImageFont.ImageFont:
    if serif:
        candidates = (
            ("georgiab.ttf", "georgia.ttf", "segoeuib.ttf", "arialbd.ttf")
            if bold
            else ("georgia.ttf", "segoeui.ttf", "arial.ttf", "DejaVuSerif.ttf")
        )
    else:
        candidates = (
            ("Montserrat-Bold.ttf", "bahnschrift.ttf", "segoeuib.ttf", "calibrib.ttf", "arialbd.ttf")
            if bold
            else ("Montserrat-Regular.ttf", "segoeui.ttf", "calibri.ttf", "arial.ttf", "DejaVuSans.ttf")
        )
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _draw_arrow_chevron(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    size: int,
    color: tuple[int, int, int, int],
    width: int = 3,
) -> None:
    """Dessine une fleche vectorielle nette (evite tout glyphe Unicode manquant)."""
    half = max(4, size // 2)
    draw.line([(cx - half, cy), (cx + half - 2, cy)], fill=color, width=width)
    draw.line([(cx + 1, cy - half + 2), (cx + half, cy), (cx + 1, cy + half - 2)], fill=color, width=width)


def _draw_text_with_shadow(
    canvas: Image.Image,
    pos: tuple[int, int],
    text: str,
    *,
    font: ImageFont.ImageFont,
    fill: tuple[int, int, int, int] = (255, 255, 255, 255),
    spacing: int = 10,
    shadow_alpha: int = 165,
) -> None:
    """Dessine un texte net avec ombre portee douce pour garantir un contraste premium."""
    shadow_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow_layer)
    sd.multiline_text((pos[0], pos[1] + 4), text, fill=(6, 10, 18, shadow_alpha), font=font, spacing=spacing)
    blurred = shadow_layer.filter(ImageFilter.GaussianBlur(radius=6))
    canvas.alpha_composite(blurred)
    ImageDraw.Draw(canvas).multiline_text(pos, text, fill=fill, font=font, spacing=spacing)


def _apply_editorial_grade(img: Image.Image) -> Image.Image:
    """Rehausse le contraste, l'eclat des couleurs et ajoute une vignette douce."""
    graded = ImageEnhance.Contrast(img).enhance(1.08)
    graded = ImageEnhance.Color(graded).enhance(1.10)
    graded = ImageEnhance.Sharpness(graded).enhance(1.06)

    w, h = graded.size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx = (xx / max(1, w - 1)) - 0.5
    cy = (yy / max(1, h - 1)) - 0.46
    dist = np.sqrt(cx * cx + cy * cy) * 1.42
    vignette = np.clip(1.0 - np.maximum(0.0, dist - 0.45) * 0.42, 0.72, 1.0)
    arr = np.asarray(graded, dtype=np.float32) * vignette[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def create_studio_mesh_backdrop(
    width: int,
    height: int,
    primary: tuple[int, int, int],
    secondary: tuple[int, int, int],
    variant: int = 0,
) -> Image.Image:
    """Genere un fond studio luxe (maillage lumineux, halos organiques et grain subtil)."""
    deep_base = _mix(primary, (10, 15, 28), 0.74)
    mid_tone = _mix(primary, (20, 35, 45), 0.48)
    glow_a = _mix(secondary, (255, 255, 255), 0.30)
    glow_b = _mix(primary, secondary, 0.45)

    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    nx = xx / max(1, width - 1)
    ny = yy / max(1, height - 1)

    # Gradient de base diagonal
    grad_t = np.clip(0.55 * ny + 0.45 * nx, 0.0, 1.0)[..., None]
    base_arr = (
        np.array(deep_base, dtype=np.float32) * (1.0 - grad_t)
        + np.array(mid_tone, dtype=np.float32) * grad_t
    )

    # Halos lumineux multi-points selon la variante
    blobs = (
        [(0.78, 0.22, 0.58, glow_a, 0.42), (0.18, 0.74, 0.65, glow_b, 0.34), (0.48, 0.46, 0.44, secondary, 0.16)]
        if variant % 2 == 0
        else [(0.24, 0.24, 0.60, glow_a, 0.40), (0.82, 0.68, 0.62, glow_b, 0.36), (0.52, 0.48, 0.42, primary, 0.20)]
    )
    for bx, by, radius, col, strength in blobs:
        dist2 = ((nx - bx) ** 2 + (ny - by) ** 2) / (radius ** 2)
        mask = np.exp(-dist2 * 2.4) * strength
        base_arr = base_arr * (1.0 - mask[..., None]) + np.array(col, dtype=np.float32) * mask[..., None]

    # Grain photographique tres fin
    rng = np.random.default_rng(42 + variant)
    noise = rng.normal(0.0, 2.4, size=(height, width, 1)).astype(np.float32)
    base_arr = np.clip(base_arr + noise, 0, 255).astype(np.uint8)
    img = Image.fromarray(base_arr, mode="RGB").convert("RGBA")

    # Anneaux fins editoriaux et bokeh subtils
    deco = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    ring_cx = int(width * (0.78 if variant % 2 == 0 else 0.22))
    ring_cy = int(height * (0.28 if variant % 2 == 0 else 0.34))
    for r_scale, alpha in ((0.28, 32), (0.40, 20)):
        rr = int(min(width, height) * r_scale)
        dd.ellipse([ring_cx - rr, ring_cy - rr, ring_cx + rr, ring_cy + rr], outline=(255, 255, 255, alpha), width=2)
    img = Image.alpha_composite(img, deco)
    return img.convert("RGB")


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
    trim_bottom_pct: float = 0.07,
    hook: str = "",
) -> Image.Image:
    """Transforme une photo brute en visuel social media haute-couture type agence."""
    colors = colors or []
    primary = _hex_to_rgb(colors[0] if colors else "", (16, 185, 129))
    secondary = _hex_to_rgb(colors[1] if len(colors) > 1 else "", _mix(primary, (255, 255, 255), 0.72))

    # Rogner le bas (ex. 7% pour retirer tout watermark) puis recadrer exactement au format cible
    bw, bh = bg_image.size
    if trim_bottom_pct > 0 and bh > 200:
        bg_image = bg_image.crop((0, 0, bw, int(bh * (1.0 - trim_bottom_pct))))

    fitted = ImageOps.fit(bg_image.convert("RGB"), (width, height), method=Image.Resampling.LANCZOS)
    graded = _apply_editorial_grade(fitted).convert("RGBA")
    canvas = graded

    # Scrim degrade cinematique fluide (haut subtil + bas editorial profond)
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    strip = Image.new("RGBA", (1, height), (0, 0, 0, 0))
    for y in range(height):
        rel = y / max(1, height - 1)
        alpha = 0
        if rel < 0.17:
            alpha = int(120 * ((1.0 - rel / 0.17) ** 1.4))
        elif rel > 0.44:
            t = (rel - 0.44) / 0.56
            alpha = int(228 * (t ** 1.45))
        strip.putpixel((0, y), (8, 12, 22, alpha))
    overlay.paste(strip.resize((width, height), Image.Resampling.BILINEAR), (0, 0))
    canvas = Image.alpha_composite(canvas, overlay)

    draw = ImageDraw.Draw(canvas)
    margin = int(width * 0.068)

    # Cadre editorial fin (filet 1px + coins d'accentuation)
    frame_pad = int(width * 0.032)
    draw.rectangle(
        [frame_pad, frame_pad, width - frame_pad, height - frame_pad],
        outline=(255, 255, 255, 42),
        width=1,
    )
    tick = int(width * 0.035)
    for tx, ty, dx, dy in (
        (frame_pad, frame_pad, 1, 1),
        (width - frame_pad, frame_pad, -1, 1),
        (frame_pad, height - frame_pad, 1, -1),
        (width - frame_pad, height - frame_pad, -1, -1),
    ):
        draw.line([(tx, ty), (tx + tick * dx, ty)], fill=(*secondary, 175), width=2)
        draw.line([(tx, ty), (tx, ty + tick * dy)], fill=(*secondary, 175), width=2)

    f_brand = _load_font(max(16, int(width * 0.022)), bold=True)
    f_pill = _load_font(max(14, int(width * 0.018)), bold=True)
    f_hook = _load_font(max(18, int(width * 0.024)), bold=False)
    f_cta = _load_font(max(17, int(width * 0.022)), bold=True)

    # En-tete verre depoli (badge marque avec point couleur + tag pilier)
    brand_txt = _smart_truncate((brand_name or "BRAND").upper(), 24)
    b_tb = draw.textbbox((0, 0), brand_txt, font=f_brand)
    b_h = 42
    b_w = (b_tb[2] - b_tb[0]) + 56
    draw.rounded_rectangle(
        [margin, margin, margin + b_w, margin + b_h],
        radius=21,
        fill=(12, 18, 30, 145),
        outline=(255, 255, 255, 95),
        width=1,
    )
    draw.ellipse([margin + 14, margin + 14, margin + 26, margin + 26], fill=(*primary, 255))
    draw.text((margin + 36, margin + 10), brand_txt, fill=(255, 255, 255, 245), font=f_brand)

    if pillar:
        p_txt = _smart_truncate(pillar.upper(), 18)
        p_tb = draw.textbbox((0, 0), p_txt, font=f_pill)
        p_w = (p_tb[2] - p_tb[0]) + 34
        draw.rounded_rectangle(
            [width - margin - p_w, margin + 2, width - margin, margin + 38],
            radius=18,
            fill=(*primary, 230),
            outline=(255, 255, 255, 65),
            width=1,
        )
        fg = (255, 255, 255, 255) if _luminance(primary) < 165 else (15, 23, 42, 255)
        draw.text((width - margin - p_w + 17, margin + 9), p_txt, fill=fg, font=f_pill)

    # Bloc typographique bas : barre d'accent + titre adapte + hook + CTA avec fleche vectorielle
    clean_title = _smart_truncate((title or "Nouvelle edition").strip(), 68)
    title_scale = 0.049 if len(clean_title) <= 32 else (0.043 if len(clean_title) <= 48 else 0.037)
    f_title = _load_font(max(26, int(width * title_scale)), bold=True)
    wrap_chars = 22 if len(clean_title) <= 32 else (26 if len(clean_title) <= 48 else 30)
    wrapped_title = textwrap.fill(clean_title, width=wrap_chars)

    cta_label = _smart_truncate((cta or "Decouvrir").strip(), 34)
    bottom_cursor = height - margin

    if cta_label:
        c_tb = draw.textbbox((0, 0), cta_label, font=f_cta)
        arrow_space = 34
        c_w = min(width - 2 * margin, (c_tb[2] - c_tb[0]) + 46 + arrow_space)
        cta_h = 48
        cta_y = bottom_cursor - cta_h
        fg = (255, 255, 255, 255) if _luminance(primary) < 165 else (15, 23, 42, 255)

        btn_shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(btn_shadow).rounded_rectangle(
            [margin + 2, cta_y + 6, margin + c_w + 2, cta_y + cta_h + 6],
            radius=24,
            fill=(0, 0, 0, 95),
        )
        canvas = Image.alpha_composite(canvas, btn_shadow.filter(ImageFilter.GaussianBlur(radius=8)))
        draw = ImageDraw.Draw(canvas)

        draw.rounded_rectangle(
            [margin, cta_y, margin + c_w, cta_y + cta_h],
            radius=24,
            fill=(*primary, 245),
            outline=(255, 255, 255, 85),
            width=1,
        )
        draw.text((margin + 24, cta_y + 12), cta_label, fill=fg, font=f_cta)
        _draw_arrow_chevron(draw, margin + c_w - 26, cta_y + cta_h // 2, 13, fg, width=2)
        bottom_cursor = cta_y - 20

    clean_hook = _smart_truncate(hook, 64) if hook and hook.strip().lower() != clean_title.lower() else ""
    if clean_hook:
        wrapped_hook = textwrap.fill(clean_hook, width=34)
        h_tb = draw.multiline_textbbox((0, 0), wrapped_hook, font=f_hook, spacing=8)
        h_h = h_tb[3] - h_tb[1]
        hook_y = bottom_cursor - h_h
        _draw_text_with_shadow(
            canvas,
            (margin, hook_y),
            wrapped_hook,
            font=f_hook,
            fill=(226, 232, 240, 235),
            spacing=8,
            shadow_alpha=135,
        )
        draw = ImageDraw.Draw(canvas)
        bottom_cursor = hook_y - 14

    if wrapped_title:
        t_tb = draw.multiline_textbbox((0, 0), wrapped_title, font=f_title, spacing=9)
        t_h = t_tb[3] - t_tb[1]
        title_y = bottom_cursor - t_h
        # Barre d'accentuation lumineuse au-dessus du titre
        bar_y = title_y - 16
        draw.rounded_rectangle([margin, bar_y, margin + 56, bar_y + 5], radius=3, fill=(*secondary, 245))
        _draw_text_with_shadow(
            canvas,
            (margin, title_y),
            wrapped_title,
            font=f_title,
            fill=(255, 255, 255, 255),
            spacing=9,
            shadow_alpha=180,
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
    """Genere un visuel studio editorial local haut de gamme (repli hors-ligne)."""
    colors = colors or []
    primary = _hex_to_rgb(colors[0] if len(colors) > 0 else "", (45, 106, 79))
    secondary = _hex_to_rgb(colors[1] if len(colors) > 1 else "", (216, 243, 220))
    accent_glow = _mix(secondary, (255, 255, 255), 0.35)

    base = create_studio_mesh_backdrop(width, height, primary, secondary, variant=0).convert("RGBA")

    margin_x = int(width * 0.08)
    card_top = int(height * 0.15)
    card_bottom = int(height * 0.87)
    card_box = [margin_x, card_top, width - margin_x, card_bottom]

    # Ombre portee profonde + carte verre depoli sombre translucide
    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [card_box[0] + 4, card_box[1] + 20, card_box[2] + 4, card_box[3] + 20],
        radius=34,
        fill=(0, 0, 0, 120),
    )
    base = Image.alpha_composite(base, shadow.filter(ImageFilter.GaussianBlur(radius=24)))

    card_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    c_draw = ImageDraw.Draw(card_layer)
    c_draw.rounded_rectangle(
        card_box,
        radius=34,
        fill=(15, 23, 42, 178),
        outline=(255, 255, 255, 58),
        width=2,
    )
    # Filet superieur couleur marque
    c_draw.rounded_rectangle(
        [card_box[0] + 36, card_box[1] + 22, card_box[0] + 132, card_box[1] + 28],
        radius=3,
        fill=(*accent_glow, 240),
    )
    base = Image.alpha_composite(base, card_layer)

    draw = ImageDraw.Draw(base)
    f_brand = _load_font(max(20, int(width * 0.025)), bold=True)
    f_pill = _load_font(max(16, int(width * 0.020)), bold=True)
    f_hook = _load_font(max(20, int(width * 0.026)), bold=False)
    f_cta = _load_font(max(18, int(width * 0.023)), bold=True)
    f_small = _load_font(max(15, int(width * 0.017)), bold=False)

    clean_brand = _smart_truncate((brand_name or "Brand").upper(), 24)
    draw.ellipse([margin_x, int(height * 0.055), margin_x + 42, int(height * 0.055) + 42], fill=(*primary, 255), outline=(255, 255, 255, 110), width=2)
    draw.text((margin_x + 14, int(height * 0.055) + 8), clean_brand[0], fill=(255, 255, 255), font=f_pill)
    draw.text((margin_x + 56, int(height * 0.055) + 8), clean_brand, fill=(255, 255, 255, 240), font=f_brand)
    draw.text((width - margin_x, int(height * 0.064)), f"{platform.upper()} · {aspect_ratio}", fill=(*accent_glow, 220), font=f_small, anchor="ra")

    inner_x = card_box[0] + int(width * 0.065)
    inner_w = (card_box[2] - card_box[0]) - int(width * 0.13)
    cursor_y = card_box[1] + int(height * 0.068)

    pill_label = _smart_truncate((pillar or platform or "EDITION").upper(), 22)
    pill_tb = draw.textbbox((0, 0), pill_label, font=f_pill)
    pill_w = min(inner_w, (pill_tb[2] - pill_tb[0]) + 44)
    draw.rounded_rectangle(
        [inner_x, cursor_y, inner_x + pill_w, cursor_y + 40],
        radius=20,
        fill=(*primary, 200),
        outline=(255, 255, 255, 75),
        width=1,
    )
    draw.text((inner_x + 22, cursor_y + 9), pill_label, fill=(255, 255, 255, 255), font=f_pill)
    cursor_y += 68

    clean_title = _smart_truncate((title or "Nouvelle publication").strip(), 72)
    title_scale = 0.048 if len(clean_title) <= 36 else 0.040
    f_title = _load_font(max(30, int(width * title_scale)), bold=True)
    wrapped_title = textwrap.fill(clean_title, width=22 if len(clean_title) <= 36 else 27)
    draw.multiline_text((inner_x, cursor_y), wrapped_title, fill=(255, 255, 255, 255), font=f_title, spacing=13)
    title_bbox = draw.multiline_textbbox((inner_x, cursor_y), wrapped_title, font=f_title, spacing=13)
    cursor_y = title_bbox[3] + 28

    draw.rounded_rectangle([inner_x, cursor_y, inner_x + 84, cursor_y + 5], radius=3, fill=(*accent_glow, 240))
    cursor_y += 28

    clean_hook = _smart_truncate(hook, 110)
    if clean_hook:
        hook_text = textwrap.fill(clean_hook, width=34)
        hook_bbox = draw.multiline_textbbox((inner_x + 22, cursor_y), hook_text, font=f_hook, spacing=10)
        if min(card_bottom - 125, hook_bbox[3] + 6) > cursor_y + 16:
            draw.rounded_rectangle([inner_x, cursor_y, inner_x + 5, min(card_bottom - 125, hook_bbox[3] + 6)], radius=3, fill=(*accent_glow, 210))
            draw.multiline_text((inner_x + 22, cursor_y), hook_text, fill=(203, 213, 225, 240), font=f_hook, spacing=10)

    cta_y = card_bottom - 90
    cta_label = _smart_truncate((cta or "Decouvrir maintenant").strip(), 32)
    cta_tb = draw.textbbox((0, 0), cta_label, font=f_cta)
    cta_w = min(int(inner_w * 0.82), (cta_tb[2] - cta_tb[0]) + 76)
    cta_fg = (255, 255, 255, 255) if _luminance(primary) < 165 else (15, 23, 42, 255)
    draw.rounded_rectangle(
        [inner_x, cta_y, inner_x + cta_w, cta_y + 52],
        radius=26,
        fill=(*primary, 245),
        outline=(255, 255, 255, 90),
        width=1,
    )
    draw.text((inner_x + 26, cta_y + 13), cta_label, fill=cta_fg, font=f_cta)
    _draw_arrow_chevron(draw, inner_x + cta_w - 26, cta_y + 26, 13, cta_fg, width=2)

    swatch_x = card_box[2] - 42
    for idx, col in enumerate((colors or ["#2D6A4F", "#D8F3DC"])[:3]):
        c_rgb = _hex_to_rgb(col, primary)
        sx = swatch_x - idx * 32
        draw.ellipse([sx - 22, cta_y + 15, sx, cta_y + 37], fill=(*c_rgb, 255), outline=(255, 255, 255, 160), width=2)

    out_dir = Path(settings.media_dir) / (tenant_id or "default")
    out_dir.mkdir(parents=True, exist_ok=True)
    file_path = out_dir / f"{uuid.uuid4().hex}.png"
    base.convert("RGB").save(file_path, format="PNG", quality=95)
    return file_path


def fetch_pollinations_raw_image(prompt: str, width: int, height: int, seed: int | None = None) -> Image.Image:
    """Telecharge une image IA generee par Pollinations.ai (avec gestion intelligente du cooldown 402/429)."""
    trimmed_prompt = _smart_truncate(prompt, 460)
    # Ajouter une ancre photographique realiste si non precisee pour eviter les rendus cartoon
    low = trimmed_prompt.lower()
    if "no cartoon" not in low and "photorealistic" not in low and "illustration" not in low:
        trimmed_prompt = f"{trimmed_prompt}, authentic commercial photography, natural lighting, no cartoon, no anime, no text"
    clean_prompt = urllib.parse.quote(trimmed_prompt)
    scale = min(1.0, 1024.0 / max(width, height))
    w = max(512, int((width * scale) // 8) * 8)
    h = max(512, int((height * scale) // 8) * 8)
    actual_seed = seed if seed is not None else random.randint(1000, 999999)

    url = f"https://image.pollinations.ai/prompt/{clean_prompt}?width={w}&height={h}&model=flux&nologo=true&enhance=true&seed={actual_seed}"
    last_exc: Exception | None = None
    for attempt in range(2):
        response = httpx.get(url, timeout=50, follow_redirects=True)
        if response.status_code in {402, 429} and attempt == 0:
            wait_sec = 0.0
            m = re.search(r"Retry after\s+(\d+(?:\.\d+)?)\s*s", response.text or "", re.IGNORECASE)
            if m:
                wait_sec = float(m.group(1))
            elif response.headers.get("retry-after"):
                try:
                    wait_sec = float(response.headers["retry-after"])
                except ValueError:
                    wait_sec = 0.0
            if 0 < wait_sec <= 28.0:
                time.sleep(wait_sec + 1.0)
                continue
        try:
            response.raise_for_status()
        except Exception as exc:
            last_exc = exc
            break
        ctype = (response.headers.get("content-type") or "").lower()
        if "image" not in ctype or len(response.content) < 4000:
            last_exc = RuntimeError("Reponse image Pollinations invalide")
            break
        return Image.open(io.BytesIO(response.content)).convert("RGB")
    if last_exc:
        raise last_exc
    raise RuntimeError("Reponse image Pollinations indisponible")


def generate_pollinations_image(
    prompt: str,
    tenant_id: str,
    width: int,
    height: int,
    *,
    brand_name: str = "Brand",
    title: str = "",
    hook: str = "",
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
        hook=hook,
        cta=cta,
        pillar=pillar,
        colors=colors,
        trim_bottom_pct=0.07,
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
    hook: str = "",
    cta: str = "",
    pillar: str = "",
    colors: list[str] | None = None,
) -> Path:
    """Genere une image via OpenAI Images API (gpt-image-1 / dall-e-3 / gpt-image-2) + composition magazine."""
    api_key = (settings.image_api_key or "").strip()
    if not api_key and settings.llm_provider.lower() == "openai":
        api_key = (settings.llm_api_key or "").strip()
    if not api_key:
        raise RuntimeError("IMAGE_API_KEY OpenAI (sk-...) manquant dans .env")

    candidates = [
        ("gpt-image-1", "1024x1536" if aspect_ratio in {"4:5", "9:16"} else ("1536x1024" if aspect_ratio == "1.91:1" else "1024x1024"), False),
        ("dall-e-3", "1024x1792" if aspect_ratio in {"4:5", "9:16"} else ("1792x1024" if aspect_ratio == "1.91:1" else "1024x1024"), True),
        ("gpt-image-2", "1024x1024", False),
    ]

    last_err = ""
    raw_img: Image.Image | None = None
    for model_id, size, send_resp_fmt in candidates:
        payload: dict = {"model": model_id, "prompt": prompt[:1000], "size": size}
        if send_resp_fmt:
            payload["response_format"] = "b64_json"
        response = httpx.post(
            "https://api.openai.com/v1/images/generations",
            headers={"Authorization": f"Bearer {api_key}"},
            json=payload,
            timeout=90,
        )
        if response.status_code >= 400:
            try:
                err_msg = response.json().get("error", {}).get("message") or response.text[:250]
            except Exception:
                err_msg = response.text[:250]
            last_err = f"Erreur OpenAI ({response.status_code}) : {err_msg}"
            if response.status_code == 400:
                continue
            raise RuntimeError(last_err)

        item = response.json()["data"][0]
        if item.get("b64_json"):
            raw = base64.b64decode(item["b64_json"])
            raw_img = Image.open(io.BytesIO(raw)).convert("RGB")
        elif item.get("url"):
            dl = httpx.get(item["url"], timeout=45, follow_redirects=True)
            dl.raise_for_status()
            raw_img = Image.open(io.BytesIO(dl.content)).convert("RGB")
        if raw_img is not None:
            break

    if raw_img is None:
        raise RuntimeError(last_err or "Erreur OpenAI Images")

    composed = compose_magazine_overlay(
        raw_img,
        width=width,
        height=height,
        brand_name=brand_name,
        title=title,
        hook=hook,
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
    hook: str = "",
    cta: str = "",
    pillar: str = "",
    colors: list[str] | None = None,
) -> Path:
    """Genere une image via Google Gemini Imagen 3 + composition magazine."""
    api_key = (settings.image_api_key or "").strip()
    if not api_key and settings.llm_provider.lower() == "gemini":
        api_key = (settings.llm_api_key or "").strip()
    if not api_key:
        raise RuntimeError("IMAGE_API_KEY Gemini (AIza...) manquant dans .env pour Google Imagen 3")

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
    if getattr(response, "status_code", 200) >= 400:
        raise RuntimeError(f"Erreur Google Imagen ({response.status_code}) : {response.text[:250]}")
    raw = base64.b64decode(response.json()["predictions"][0]["bytesBase64Encoded"])
    raw_img = Image.open(io.BytesIO(raw)).convert("RGB")
    composed = compose_magazine_overlay(
        raw_img,
        width=width,
        height=height,
        brand_name=brand_name,
        title=title,
        hook=hook,
        cta=cta,
        pillar=pillar,
        colors=colors,
        trim_bottom_pct=0.0,
    )

    return _save_composed_png(composed, tenant_id)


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
    hook: str = "",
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
        hook=hook,
        cta=cta,
        pillar=pillar,
        colors=colors,
        trim_bottom_pct=0.0,
    )
    return _save_composed_png(composed, tenant_id)


def generate_creatomate_image(
    *,
    tenant_id: str,
    width: int = 1080,
    height: int = 1080,
    brand_name: str = "Brand",
    title: str = "",
    hook: str = "",
    cta: str = "",
    pillar: str = "",
    colors: list[str] | None = None,
) -> Path:
    """Genere un visuel PNG via Creatomate API v2."""
    from app.tools.creatomate_client import render_creatomate_media

    raw_png = render_creatomate_media(
        output_format="png",
        width=width,
        height=height,
        brand_name=brand_name,
        title=title,
        hook=hook,
        cta=cta,
        pillar=pillar,
        colors=colors,
    )
    out_dir = Path(settings.media_dir) / (tenant_id or "default")
    out_dir.mkdir(parents=True, exist_ok=True)
    file_path = out_dir / f"{uuid.uuid4().hex}.png"
    file_path.write_bytes(raw_png)
    return file_path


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
    if getattr(resp, "status_code", 200) >= 400:
        detail = ""
        try:
            detail = resp.json().get("detail") or resp.text[:250]
        except Exception:
            detail = resp.text[:250]
        raise RuntimeError(f"Erreur fal.ai ({resp.status_code}) : {detail}")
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
    hook: str = "",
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
        hook=hook,
        cta=cta,
        pillar=pillar,
        colors=colors,
        trim_bottom_pct=0.0,
    )
    return _save_composed_png(composed, tenant_id)


def fetch_comfyui_raw_image(prompt: str, width: int, height: int) -> Image.Image:
    """Genere une image IA sur serveur ComfyUI distant (ex. Kaggle T4 x2 / Colab)."""
    from app.tools.comfyui_client import (
        build_image_workflow,
        download_output,
        get_comfyui_base_url,
        pick_checkpoint,
        submit_and_wait,
    )

    base_url = get_comfyui_base_url()
    ckpt = pick_checkpoint(
        base_url,
        configured=settings.comfyui_image_ckpt,
        prefer_keywords=("turbo", "juggernaut", "xl", "flux", "dream"),
        exclude_keywords=("ltx", "wan", "svd"),
    )
    wf = build_image_workflow(ckpt, prompt, width, height)
    outputs = submit_and_wait(base_url, wf, poll_timeout=180)
    for node_out in outputs.values():
        images = node_out.get("images") or []
        if images:
            raw = download_output(base_url, images[0])
            return Image.open(io.BytesIO(raw)).convert("RGB")
    raise RuntimeError("Aucune image retournee par ComfyUI")


def generate_comfyui_image(
    prompt: str,
    tenant_id: str,
    *,
    width: int = 1080,
    height: int = 1080,
    brand_name: str = "Brand",
    title: str = "",
    hook: str = "",
    cta: str = "",
    pillar: str = "",
    colors: list[str] | None = None,
) -> Path:
    """Genere une image sur Kaggle/Colab ComfyUI + composition magazine de marque."""
    raw_img = fetch_comfyui_raw_image(prompt, width, height)
    composed = compose_magazine_overlay(
        raw_img,
        width=width,
        height=height,
        brand_name=brand_name,
        title=title,
        hook=hook,
        cta=cta,
        pillar=pillar,
        colors=colors,
        trim_bottom_pct=0.0,
    )
    return _save_composed_png(composed, tenant_id)
