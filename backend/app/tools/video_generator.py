"""Outil de generation de videos MP4 cinematiques (Ken Burns zoom/pan sur photos IA + overlay anime)."""
import concurrent.futures
import shutil
import subprocess
import textwrap
import time
import uuid
from pathlib import Path

import cv2
import httpx
import numpy as np
from PIL import Image, ImageDraw, ImageOps

from app.config import settings
from app.tools.image_generator import (
    _hex_to_rgb,
    _load_font,
    _luminance,
    _mix,
    fetch_fal_raw_image_and_url,
    fetch_pollinations_raw_image,
    fetch_together_raw_image,
)


def resolve_video_dimensions(platform: str, post_format: str) -> tuple[str, int, int]:
    """Dimensions optimales (multiples de 2 pour H.264) selon la plateforme et le format."""
    plat = (platform or "instagram").strip().lower()
    fmt = (post_format or "reel").strip().lower()

    if fmt in {"reel", "story"} or plat == "instagram":
        return ("9:16", 720, 1280)
    if plat == "facebook" and fmt == "video":
        return ("16:9", 1280, 720)
    return ("1:1", 720, 720)


def _ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _ken_burns_crop(
    src: Image.Image,
    *,
    width: int,
    height: int,
    t: float,
    zoom_start: float = 1.0,
    zoom_end: float = 1.15,
    pan_dir: int = 1,
) -> Image.Image:
    """Extrait un cadrage anime (zoom + travelling doux) sur une image source."""
    # Rogner legerement le bas (6%) pour masquer tout watermark eventuel
    sw, sh = src.size
    clean_src = src.crop((0, 0, sw, int(sh * 0.94))) if sh > 200 else src
    fitted = ImageOps.fit(clean_src, (int(width * 1.2), int(height * 1.2)), method=Image.Resampling.BILINEAR)
    fw, fh = fitted.size

    zoom = zoom_start + (zoom_end - zoom_start) * _ease_in_out(t)
    crop_w = int(width / zoom * 1.15)
    crop_h = int(height / zoom * 1.15)
    crop_w = min(fw, max(width // 2, crop_w))
    crop_h = min(fh, max(height // 2, crop_h))

    max_dx = max(0, fw - crop_w)
    max_dy = max(0, fh - crop_h)
    pan_t = _ease_in_out(t) if pan_dir > 0 else (1.0 - _ease_in_out(t))
    x0 = int(max_dx * pan_t)
    y0 = int(max_dy * (0.35 + 0.3 * pan_t))

    cropped = fitted.crop((x0, y0, x0 + crop_w, y0 + crop_h))
    return cropped.resize((width, height), Image.Resampling.BILINEAR)


def _build_scrim(width: int, height: int) -> Image.Image:
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    strip = Image.new("RGBA", (1, height), (0, 0, 0, 0))
    for y in range(height):
        rel = y / max(1, height - 1)
        alpha = 0
        if rel < 0.16:
            alpha = int(125 * (1.0 - rel / 0.16))
        elif rel > 0.48:
            t = (rel - 0.48) / 0.52
            alpha = int(220 * (t ** 1.25))
        strip.putpixel((0, y), (8, 12, 22, alpha))
    overlay.paste(strip.resize((width, height), Image.Resampling.BILINEAR), (0, 0))
    return overlay


def _fallback_scene_image(width: int, height: int, primary: tuple[int, int, int], secondary: tuple[int, int, int], seed: int) -> Image.Image:
    bg_light = _mix(secondary, (255, 255, 255), 0.35)
    bg_warm = _mix(primary, (15, 23, 42), 0.2)
    img = Image.new("RGB", (width, height))
    strip = Image.new("RGB", (1, height))
    for y in range(height):
        t = y / max(1, height - 1)
        strip.putpixel((0, y), _mix(bg_light, bg_warm, t) if seed == 1 else _mix(bg_warm, primary, t))
    img.paste(strip.resize((width, height), Image.Resampling.BILINEAR), (0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([int(width * 0.45), int(height * 0.12), int(width * 1.1), int(height * 0.55)], fill=_mix(primary, (255, 255, 255), 0.45))
    draw.ellipse([-int(width * 0.2), int(height * 0.45), int(width * 0.55), int(height * 0.95)], fill=_mix(secondary, primary, 0.35))
    return img


def _fetch_two_ai_scenes(
    prompt: str,
    width: int,
    height: int,
    primary: tuple[int, int, int],
    secondary: tuple[int, int, int],
    scene1_prompt: str = "",
    scene2_prompt: str = "",
    provider: str = "pollinations",
) -> tuple[Image.Image, Image.Image]:
    """Recupere 2 scenes photo IA complementaires en parallele (Together FLUX / Pollinations, avec repli local)."""
    p1 = scene1_prompt or f"{prompt} close-up lifestyle shot warm natural lighting"
    p2 = scene2_prompt or f"{prompt} wide editorial composition studio aesthetic"

    def _get(p: str, seed: int) -> Image.Image:
        if provider == "together":
            return fetch_together_raw_image(p, width, height)
        return fetch_pollinations_raw_image(p, width, height, seed=seed)

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_get, p1, 42)
            f2 = pool.submit(_get, p2, 108)
            return f1.result(timeout=60), f2.result(timeout=60)
    except Exception:
        if provider == "together":
            raise
        return (
            _fallback_scene_image(width, height, primary, secondary, 1),
            _fallback_scene_image(width, height, primary, secondary, 2),
        )


def generate_fal_ai_video(
    *,
    tenant_id: str,
    prompt: str,
    aspect_ratio: str = "9:16",
    poll_timeout: int = 180,
) -> tuple[Path, Path]:
    """Genere une vraie video IA PRO via fal.ai (FLUX.1.1 Pro -> Wan 2.1 / Kling Image-to-Video)."""
    key = (settings.fal_api_key or "").strip()
    if not key:
        raise RuntimeError("FAL_API_KEY manquant dans .env pour la video IA fal.ai")

    # Etape 1 : Generer l'image hero haute qualite avec FLUX.1.1 Pro
    hero_img, hero_url = fetch_fal_raw_image_and_url(prompt, aspect_ratio)

    # Etape 2 : Soumettre le job Image-to-Video sur queue.fal.run
    model = (settings.fal_video_model or "fal-ai/wan-i2v").strip("/")
    headers = {"Authorization": f"Key {key}", "Content-Type": "application/json"}
    submit = httpx.post(
        f"https://queue.fal.run/{model}",
        headers=headers,
        json={
            "prompt": f"Smooth cinematic camera motion, subtle natural movement, {prompt[:400]}",
            "image_url": hero_url,
            "aspect_ratio": aspect_ratio if aspect_ratio in {"16:9", "9:16", "1:1"} else "9:16",
        },
        timeout=60,
    )
    submit.raise_for_status()
    job = submit.json()
    status_url = job.get("status_url")
    response_url = job.get("response_url")
    if not status_url or not response_url:
        raise RuntimeError("Reponse queue fal.ai incomplete (status_url/response_url manquant)")

    deadline = time.time() + poll_timeout
    while time.time() < deadline:
        st = httpx.get(status_url, headers=headers, timeout=30)
        st.raise_for_status()
        status_val = (st.json().get("status") or "").upper()
        if status_val == "COMPLETED":
            break
        if status_val in {"FAILED", "CANCELLED"}:
            raise RuntimeError(f"Generation video fal.ai echouee : {st.text[:250]}")
        time.sleep(3)
    else:
        raise TimeoutError("Delai d'attente depasse pour la generation video fal.ai")

    res = httpx.get(response_url, headers=headers, timeout=45)
    res.raise_for_status()
    video_url = (res.json().get("video") or {}).get("url") or ""
    if not video_url:
        raise RuntimeError("Resultat fal.ai sans URL video")

    dl = httpx.get(video_url, timeout=90, follow_redirects=True)
    dl.raise_for_status()

    out_dir = Path(settings.media_dir) / (tenant_id or "default")
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = uuid.uuid4().hex
    video_path = out_dir / f"{stem}.mp4"
    poster_path = out_dir / f"{stem}_poster.png"
    video_path.write_bytes(dl.content)
    hero_img.save(poster_path, format="PNG")
    return video_path, poster_path


def generate_local_branded_video(
    *,
    tenant_id: str,
    title: str,
    hook: str = "",
    cta: str = "",
    pillar: str = "",
    brand_name: str = "Brand",
    colors: list[str] | None = None,
    platform: str = "instagram",
    aspect_ratio: str = "9:16",
    width: int = 720,
    height: int = 1280,
    duration_seconds: float = 5.0,
    fps: int = 18,
    provider: str = "local",
    prompt: str = "",
    scene1_prompt: str = "",
    scene2_prompt: str = "",
) -> tuple[Path, Path]:
    """Genere une video MP4 cinematique (Ken Burns sur visuels IA + transitions + CTA anime)."""
    colors = colors or []
    primary = _hex_to_rgb(colors[0] if len(colors) > 0 else "", (16, 185, 129))
    secondary = _hex_to_rgb(colors[1] if len(colors) > 1 else "", (209, 250, 229))

    if provider in {"pollinations", "together", "openai", "gemini"} and (prompt or scene1_prompt):
        scene1, scene2 = _fetch_two_ai_scenes(
            prompt,
            width,
            height,
            primary,
            secondary,
            scene1_prompt=scene1_prompt,
            scene2_prompt=scene2_prompt,
            provider=provider,
        )
    else:
        scene1 = _fallback_scene_image(width, height, primary, secondary, 1)
        scene2 = _fallback_scene_image(width, height, primary, secondary, 2)

    scrim = _build_scrim(width, height)
    fonts = {
        "brand": _load_font(max(18, int(width * 0.028)), bold=True),
        "pill": _load_font(max(14, int(width * 0.022)), bold=True),
        "title": _load_font(max(28, int(width * 0.052)), bold=True),
        "hook": _load_font(max(20, int(width * 0.034)), bold=False),
        "cta": _load_font(max(18, int(width * 0.028)), bold=True),
    }

    total_frames = max(16, int(duration_seconds * fps))
    out_dir = Path(settings.media_dir) / (tenant_id or "default")
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = uuid.uuid4().hex
    video_path = out_dir / f"{stem}.mp4"
    poster_path = out_dir / f"{stem}_poster.png"

    margin = int(width * 0.07)
    brand_txt = (brand_name or "BRAND").upper()[:24]
    pill_txt = (pillar or "REEL").upper()[:18]
    wrapped_hook = textwrap.fill((hook or title or "Decouvrez la nouveaute").strip(), width=20 if width < 900 else 28)
    wrapped_title = textwrap.fill((title or brand_name).strip(), width=20 if width < 900 else 28)
    cta_label = (cta or "Decouvrir maintenant →").strip()[:30]

    frames: list[Image.Image] = []
    for idx in range(total_frames):
        p = idx / max(1, total_frames - 1)

        # Scene 1 (0 -> 0.55), fondu enchaine (0.42 -> 0.58), Scene 2 (0.45 -> 1.0)
        if p < 0.42:
            bg = _ken_burns_crop(scene1, width=width, height=height, t=p / 0.55, zoom_start=1.0, zoom_end=1.14, pan_dir=1)
        elif p <= 0.58:
            blend_t = (p - 0.42) / 0.16
            bg1 = _ken_burns_crop(scene1, width=width, height=height, t=p / 0.55, zoom_start=1.0, zoom_end=1.14, pan_dir=1)
            bg2 = _ken_burns_crop(scene2, width=width, height=height, t=(p - 0.42) / 0.58, zoom_start=1.02, zoom_end=1.16, pan_dir=-1)
            bg = Image.blend(bg1, bg2, _ease_in_out(blend_t))
        else:
            bg = _ken_burns_crop(scene2, width=width, height=height, t=(p - 0.42) / 0.58, zoom_start=1.02, zoom_end=1.16, pan_dir=-1)

        comp = Image.alpha_composite(bg.convert("RGBA"), scrim)
        draw = ImageDraw.Draw(comp)

        # En-tete marque flottant
        b_tb = draw.textbbox((0, 0), brand_txt, font=fonts["brand"])
        b_w = (b_tb[2] - b_tb[0]) + 36
        draw.rounded_rectangle([margin, margin, margin + b_w, margin + 40], radius=20, fill=(15, 23, 42, 175), outline=(255, 255, 255, 95), width=2)
        draw.text((margin + 18, margin + 9), brand_txt, fill=(255, 255, 255, 255), font=fonts["brand"])

        p_tb = draw.textbbox((0, 0), pill_txt, font=fonts["pill"])
        p_w = (p_tb[2] - p_tb[0]) + 30
        draw.rounded_rectangle([width - margin - p_w, margin, width - margin, margin + 36], radius=18, fill=(*primary, 230))
        fg = (255, 255, 255, 255) if _luminance(primary) < 165 else (15, 23, 42, 255)
        draw.text((width - margin - p_w + 15, margin + 8), pill_txt, fill=fg, font=fonts["pill"])

        # Typographie cinetique en bas
        bar_y = height - int(margin * 0.75)
        bottom_y = bar_y - 28

        if p < 0.48:
            slide_y = int((1.0 - _ease_in_out(min(1.0, p / 0.16))) * 28)
            tb = draw.multiline_textbbox((0, 0), wrapped_hook, font=fonts["title"], spacing=10)
            draw.multiline_text((margin, bottom_y - (tb[3] - tb[1]) + slide_y), wrapped_hook, fill=(255, 255, 255, 255), font=fonts["title"], spacing=10)
        else:
            local_t = _ease_in_out(min(1.0, (p - 0.48) / 0.18))
            slide_y = int((1.0 - local_t) * 24)
            c_tb = draw.textbbox((0, 0), cta_label, font=fonts["cta"])
            c_w = min(width - 2 * margin, (c_tb[2] - c_tb[0]) + 46)
            cta_y = bottom_y - 46 + slide_y
            draw.rounded_rectangle([margin, cta_y, margin + c_w, cta_y + 46], radius=23, fill=(*primary, 245))
            draw.text((margin + 23, cta_y + 10), cta_label, fill=fg, font=fonts["cta"])

            t_tb = draw.multiline_textbbox((0, 0), wrapped_title, font=fonts["title"], spacing=10)
            draw.multiline_text((margin, cta_y - 18 - (t_tb[3] - t_tb[1])), wrapped_title, fill=(255, 255, 255, 255), font=fonts["title"], spacing=10)

        # Barre de progression fluide
        bar_w = width - 2 * margin
        draw.rounded_rectangle([margin, bar_y, margin + bar_w, bar_y + 5], radius=3, fill=(255, 255, 255, 70))
        draw.rounded_rectangle([margin, bar_y, margin + max(8, int(bar_w * p)), bar_y + 5], radius=3, fill=(*primary, 255))

        frames.append(comp.convert("RGB"))

    # Sauvegarder le poster PNG depuis une frame riche de la Scene 2
    frames[int(len(frames) * 0.72)].save(poster_path, format="PNG")

    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        cmd = [
            ffmpeg_bin,
            "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", f"{width}x{height}",
            "-r", str(fps),
            "-i", "-",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(video_path),
        ]
        raw_bytes = b"".join(fr.tobytes() for fr in frames)
        res = subprocess.run(cmd, input=raw_bytes, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=60)
        if res.returncode != 0 or not video_path.exists():
            err = (res.stderr or b"").decode("utf-8", errors="ignore")
            raise RuntimeError(f"Echec encodage ffmpeg : {err[:300]}")
    else:
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(video_path), fourcc, float(fps), (width, height))
        if not writer.isOpened():
            raise RuntimeError("Impossible d'ouvrir VideoWriter OpenCV")
        for fr in frames:
            writer.write(cv2.cvtColor(np.array(fr), cv2.COLOR_RGB2BGR))
        writer.release()

    return video_path, poster_path
