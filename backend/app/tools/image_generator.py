"""Outil de generation d'images multi-fournisseurs (local Pillow ou OpenAI Images)."""
import base64
import textwrap
import uuid
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFont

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


def _load_font(size: int) -> ImageFont.ImageFont:
    for candidate in ("arial.ttf", "DejaVuSans.ttf", "segoeui.ttf"):
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def generate_local_branded_image(
    *,
    tenant_id: str,
    title: str,
    hook: str,
    brand_name: str,
    colors: list[str],
    platform: str,
    aspect_ratio: str,
    width: int,
    height: int,
) -> Path:
    """Genere un visuel PNG local harmonise avec la charte graphique de la marque."""
    primary = _hex_to_rgb(colors[0] if len(colors) > 0 else "", (45, 106, 79))
    secondary = _hex_to_rgb(colors[1] if len(colors) > 1 else "", (216, 243, 220))
    text_dark = (15, 23, 42)
    white = (255, 255, 255)

    img = Image.new("RGB", (width, height), secondary)
    draw = ImageDraw.Draw(img)

    # Bandeau superieur marque
    header_h = int(height * 0.16)
    draw.rectangle([0, 0, width, header_h], fill=primary)

    # Formes geometriques decoratives
    circle_r = int(min(width, height) * 0.22)
    draw.ellipse(
        [width - circle_r - 40, height - circle_r - 40, width + 40, height + 40],
        fill=primary,
    )

    # Carte centrale blanche
    margin = int(width * 0.08)
    card_top = int(height * 0.23)
    card_bottom = int(height * 0.84)
    draw.rounded_rectangle(
        [margin, card_top, width - margin, card_bottom],
        radius=28,
        fill=white,
        outline=primary,
        width=6,
    )

    font_brand = _load_font(max(24, int(width * 0.036)))
    font_title = _load_font(max(32, int(width * 0.052)))
    font_body = _load_font(max(22, int(width * 0.030)))
    font_badge = _load_font(max(18, int(width * 0.024)))

    draw.text((margin, int(header_h * 0.32)), (brand_name or "BRAND").upper(), fill=white, font=font_brand)
    draw.text(
        (width - margin - 260, int(header_h * 0.36)),
        f"{platform.upper()} • {aspect_ratio}",
        fill=secondary,
        font=font_badge,
    )

    wrapped_title = textwrap.fill(title or "Nouvelle publication", width=24)
    draw.multiline_text(
        (margin + 48, card_top + 64),
        wrapped_title,
        fill=text_dark,
        font=font_title,
        spacing=12,
    )

    if hook:
        wrapped_hook = textwrap.fill(hook, width=34)
        draw.multiline_text(
            (margin + 48, card_top + int((card_bottom - card_top) * 0.52)),
            wrapped_hook,
            fill=primary,
            font=font_body,
            spacing=10,
        )

    out_dir = Path(settings.media_dir) / (tenant_id or "default")
    out_dir.mkdir(parents=True, exist_ok=True)
    file_path = out_dir / f"{uuid.uuid4().hex}.png"
    img.save(file_path, format="PNG")
    return file_path


def generate_openai_image(prompt: str, tenant_id: str, aspect_ratio: str) -> Path:
    """Genere une image via OpenAI Images API (gpt-image-1 / dall-e-3)."""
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
    b64 = response.json()["data"][0]["b64_json"]
    raw = base64.b64decode(b64)

    out_dir = Path(settings.media_dir) / (tenant_id or "default")
    out_dir.mkdir(parents=True, exist_ok=True)
    file_path = out_dir / f"{uuid.uuid4().hex}.png"
    file_path.write_bytes(raw)
    return file_path
