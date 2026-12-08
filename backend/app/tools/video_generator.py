"""Outil de generation de videos MP4 cinematiques (3 actes, Ken Burns fluide 24fps, typographie cinetique & audio ambiant)."""
import concurrent.futures
import math
import shutil
import subprocess
import tempfile
import textwrap
import time
import uuid
import wave
from pathlib import Path

import cv2
import httpx
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from app.config import settings
from app.tools.image_generator import (
    _apply_editorial_grade,
    _draw_arrow_chevron,
    _draw_text_with_shadow,
    _hex_to_rgb,
    _load_font,
    _luminance,
    _mix,
    _smart_truncate,
    create_studio_mesh_backdrop,
    fetch_comfyui_raw_image,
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


def _ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def _prepare_three_shots_from_hero(hero: Image.Image, width: int, height: int, primary: tuple[int, int, int]) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Cree 3 plans distincts (plan large, plan detail macro, fond floute luxe) depuis une photo IA."""
    sw, sh = hero.size
    clean = hero.crop((0, 0, sw, int(sh * 0.93))) if sh > 200 else hero
    cw, ch = clean.size

    # Plan 1 : cadrage large editorial avec rehaussement couleurs
    shot1 = _apply_editorial_grade(ImageOps.fit(clean, (int(width * 1.22), int(height * 1.22)), method=Image.Resampling.LANCZOS))

    # Plan 2 : recadrage detail rapproche (tiers superieur/central) + touche chaleureuse
    inset_x = int(cw * 0.14)
    inset_y = int(ch * 0.10)
    detail_crop = clean.crop((inset_x, inset_y, cw - inset_x // 2, ch - inset_y))
    shot2 = ImageOps.fit(detail_crop, (int(width * 1.22), int(height * 1.22)), method=Image.Resampling.LANCZOS)
    shot2 = ImageEnhance.Contrast(ImageEnhance.Color(shot2).enhance(1.16)).enhance(1.10)

    # Plan 3 : arriere-plan atmospherique floute + teinte sombre de marque
    bg3 = ImageOps.fit(clean, (width, height), method=Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(radius=22))
    tint = Image.new("RGB", (width, height), _mix(primary, (8, 12, 22), 0.78))
    shot3 = Image.blend(bg3, tint, 0.56)
    return shot1, shot2, shot3


def _fetch_cinematic_scenes(
    prompt: str,
    width: int,
    height: int,
    primary: tuple[int, int, int],
    secondary: tuple[int, int, int],
    scene1_prompt: str = "",
    scene2_prompt: str = "",
    provider: str = "pollinations",
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Recupere des scenes IA (1 appel Pollinations anti-402 ou 2 appels Together, sinon maillage luxe)."""
    p1 = scene1_prompt or f"{prompt}, wide editorial lifestyle photography, warm natural sunlight, no text"
    p2 = scene2_prompt or f"{prompt}, intimate close-up product photography, studio bokeh, no text"

    if provider == "together":
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(fetch_together_raw_image, p1, width, height)
            f2 = pool.submit(fetch_together_raw_image, p2, width, height)
            raw1, raw2 = f1.result(timeout=65), f2.result(timeout=65)
        shot1 = _apply_editorial_grade(ImageOps.fit(raw1, (int(width * 1.22), int(height * 1.22)), method=Image.Resampling.LANCZOS))
        shot2 = _apply_editorial_grade(ImageOps.fit(raw2, (int(width * 1.22), int(height * 1.22)), method=Image.Resampling.LANCZOS))
        bg3 = ImageOps.fit(raw2, (width, height), method=Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(radius=22))
        tint = Image.new("RGB", (width, height), _mix(primary, (8, 12, 22), 0.78))
        return shot1, shot2, Image.blend(bg3, tint, 0.56)

    if provider == "comfyui":
        hero = fetch_comfyui_raw_image(p1, width, height)
        return _prepare_three_shots_from_hero(hero, width, height, primary)

    if provider in {"pollinations", "openai", "gemini"}:
        try:
            hero = fetch_pollinations_raw_image(p1, width, height)
            return _prepare_three_shots_from_hero(hero, width, height, primary)
        except Exception:
            pass

    # Repli studio local haut de gamme (3 ambiances lumineuses distinctes)
    s1 = create_studio_mesh_backdrop(int(width * 1.22), int(height * 1.22), primary, secondary, variant=0)
    s2 = create_studio_mesh_backdrop(int(width * 1.22), int(height * 1.22), secondary, primary, variant=1)
    s3 = create_studio_mesh_backdrop(width, height, primary, secondary, variant=2).filter(ImageFilter.GaussianBlur(radius=8))
    return s1, s2, s3


def _ken_burns_crop(
    fitted: Image.Image,
    *,
    width: int,
    height: int,
    t: float,
    zoom_start: float = 1.0,
    zoom_end: float = 1.16,
    pan_dir: int = 1,
) -> Image.Image:
    """Extrait un cadrage anime fluide (zoom + travelling courbe S)."""
    fw, fh = fitted.size
    eased = _ease_in_out(t)
    zoom = zoom_start + (zoom_end - zoom_start) * eased
    crop_w = min(fw, max(width // 2, int(fw / zoom * 0.96)))
    crop_h = min(fh, max(height // 2, int(fh / zoom * 0.96)))

    max_dx = max(0, fw - crop_w)
    max_dy = max(0, fh - crop_h)
    pan_t = eased if pan_dir > 0 else (1.0 - eased)
    x0 = int(max_dx * pan_t)
    y0 = int(max_dy * (0.30 + 0.40 * pan_t))

    cropped = fitted.crop((x0, y0, x0 + crop_w, y0 + crop_h))
    return cropped.resize((width, height), Image.Resampling.BICUBIC)


def _build_scrim(width: int, height: int) -> Image.Image:
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    strip = Image.new("RGBA", (1, height), (0, 0, 0, 0))
    for y in range(height):
        rel = y / max(1, height - 1)
        alpha = 0
        if rel < 0.18:
            alpha = int(125 * ((1.0 - rel / 0.18) ** 1.3))
        elif rel > 0.42:
            t = (rel - 0.42) / 0.58
            alpha = int(225 * (t ** 1.35))
        strip.putpixel((0, y), (8, 12, 22, alpha))
    overlay.paste(strip.resize((width, height), Image.Resampling.BILINEAR), (0, 0))
    return overlay


def _draw_bokeh_motes(layer: Image.Image, p: float, width: int, height: int, glow_rgb: tuple[int, int, int]) -> None:
    """Ajoute quelques particules lumineuses douces en mouvement continu."""
    d = ImageDraw.Draw(layer)
    motes = (
        (0.16, 0.72, 14, 0.12, 0.25, 36),
        (0.84, 0.26, 20, -0.09, 0.18, 28),
        (0.42, 0.44, 10, 0.10, -0.16, 42),
        (0.72, 0.62, 16, -0.12, -0.14, 30),
        (0.28, 0.28, 12, 0.08, 0.14, 34),
    )
    for bx, by, rad, vx, vy, max_a in motes:
        cx = int(((bx + vx * p) % 1.0) * width)
        cy = int(((by + vy * p) % 1.0) * height)
        pulse = 0.6 + 0.4 * math.sin(p * math.pi * 4.0 + bx * 10.0)
        alpha = int(max_a * pulse)
        d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(*glow_rgb, alpha))


def _synthesize_ambient_wav(wav_path: Path, duration_seconds: float, sample_rate: int = 22050) -> None:
    """Genere un pad harmonique stereo tres doux (accord majeur 9e) pour les Reels MP4."""
    n_samples = int(duration_seconds * sample_rate)
    t = np.linspace(0.0, duration_seconds, n_samples, endpoint=False, dtype=np.float32)

    # Accord chaleureux Cmaj9 tres doux (130.81, 196.00, 246.94, 293.66 Hz)
    freqs = (130.81, 196.00, 246.94, 293.66)
    signal = np.zeros_like(t)
    for idx, f in enumerate(freqs):
        lfo = 0.85 + 0.15 * np.sin(2.0 * np.pi * (0.22 + idx * 0.07) * t)
        signal += np.sin(2.0 * np.pi * f * t + idx * 0.6) * lfo / len(freqs)

    # Enveloppe fade-in 0.8s et fade-out 1.1s + volume discret (-22 dB)
    fade_in = min(n_samples // 3, int(0.8 * sample_rate))
    fade_out = min(n_samples // 3, int(1.1 * sample_rate))
    env = np.ones_like(t)
    if fade_in > 0:
        env[:fade_in] = np.linspace(0.0, 1.0, fade_in)
    if fade_out > 0:
        env[-fade_out:] = np.linspace(1.0, 0.0, fade_out)

    pcm = np.clip(signal * env * 0.11 * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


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

    hero_img, hero_url = fetch_fal_raw_image_and_url(prompt, aspect_ratio)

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


def generate_comfyui_video(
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
    duration_seconds: float = 6.0,
    prompt: str = "",
    scene1_prompt: str = "",
    scene2_prompt: str = "",
) -> tuple[Path, Path]:
    """Genere une video MP4 via ComfyUI Kaggle (LTX-Video natif si installe, sinon Reel 3 actes depuis image GPU ComfyUI)."""
    from app.tools.comfyui_client import (
        build_ltx_video_workflow,
        download_output,
        fetch_object_info,
        get_comfyui_base_url,
        pick_checkpoint,
        pick_clip_model,
        submit_and_wait,
    )

    base_url = get_comfyui_base_url()
    obj_info = fetch_object_info(base_url)
    has_ltx_nodes = all(n in obj_info for n in ("EmptyLTXVLatentVideo", "LTXVConditioning", "SaveVideo", "CLIPLoader"))

    if has_ltx_nodes:
        try:
            ltx_ckpt = pick_checkpoint(base_url, configured=settings.comfyui_video_ckpt, prefer_keywords=("ltx",))
            if "ltx" in ltx_ckpt.lower():
                clip_name = pick_clip_model(base_url, prefer_keywords=("t5",))
                wf = build_ltx_video_workflow(ltx_ckpt, clip_name, prompt or scene1_prompt, width, height)
                outputs = submit_and_wait(base_url, wf, poll_timeout=300)
                for node_out in outputs.values():
                    media_list = node_out.get("videos") or node_out.get("gifs") or node_out.get("images") or []
                    for item in media_list:
                        fname = item.get("filename") or ""
                        if fname.lower().endswith(".mp4"):
                            raw_mp4 = download_output(base_url, item)
                            out_dir = Path(settings.media_dir) / (tenant_id or "default")
                            out_dir.mkdir(parents=True, exist_ok=True)
                            stem = uuid.uuid4().hex
                            vpath = out_dir / f"{stem}.mp4"
                            ppath = out_dir / f"{stem}_poster.png"
                            vpath.write_bytes(raw_mp4)
                            cap = cv2.VideoCapture(str(vpath))
                            ok, frame = cap.read()
                            cap.release()
                            if ok and frame is not None:
                                Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).save(ppath, format="PNG")
                            else:
                                create_studio_mesh_backdrop(width, height, (16, 185, 129), (209, 250, 229)).save(ppath, format="PNG")
                            return vpath, ppath
        except Exception:
            pass

    # Fallback ultra-rapide sur le meme serveur Kaggle : photo SDXL GPU -> Reel 24fps 3 actes
    return generate_local_branded_video(
        tenant_id=tenant_id,
        title=title,
        hook=hook,
        cta=cta,
        pillar=pillar,
        brand_name=brand_name,
        colors=colors,
        platform=platform,
        aspect_ratio=aspect_ratio,
        width=width,
        height=height,
        duration_seconds=duration_seconds,
        provider="comfyui",
        prompt=prompt,
        scene1_prompt=scene1_prompt,
        scene2_prompt=scene2_prompt,
    )


def generate_creatomate_video(
    *,
    tenant_id: str,
    title: str,
    hook: str = "",
    cta: str = "",
    pillar: str = "",
    brand_name: str = "Brand",
    description: str = "",
    product_name: str = "",
    price_text: str = "",
    logo_url: str = "",
    prompt: str = "",
    colors: list[str] | None = None,
    width: int = 1080,
    height: int = 1080,
) -> tuple[Path, Path]:
    """Genere une video MP4 motion-graphics via Creatomate API v2 + extrait son poster PNG."""
    from app.tools.creatomate_client import render_creatomate_media

    raw_mp4 = render_creatomate_media(
        output_format="mp4",
        width=width,
        height=height,
        brand_name=brand_name,
        title=title,
        hook=hook,
        cta=cta,
        pillar=pillar,
        description=description,
        product_name=product_name,
        price_text=price_text,
        logo_url=logo_url,
        prompt=prompt,
        colors=colors,
    )
    out_dir = Path(settings.media_dir) / (tenant_id or "default")
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = uuid.uuid4().hex
    video_path = out_dir / f"{stem}.mp4"
    poster_path = out_dir / f"{stem}_poster.png"
    video_path.write_bytes(raw_mp4)

    cap = cv2.VideoCapture(str(video_path))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    if total > 10:
        cap.set(cv2.CAP_PROP_POS_FRAMES, min(total - 1, max(1, int(total * 0.35))))
    ok, frame = cap.read()
    cap.release()
    if ok and frame is not None:
        Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).save(poster_path, format="PNG")
    else:
        create_studio_mesh_backdrop(width, height, (16, 185, 129), (209, 250, 229)).save(poster_path, format="PNG")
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
    duration_seconds: float = 6.0,
    fps: int = 24,
    provider: str = "local",
    prompt: str = "",
    scene1_prompt: str = "",
    scene2_prompt: str = "",
) -> tuple[Path, Path]:
    """Genere un Reel/Video MP4 cinematique en 3 actes (Ken Burns 24fps, verre depoli, CTA anime & audio doux)."""
    colors = colors or []
    primary = _hex_to_rgb(colors[0] if len(colors) > 0 else "", (16, 185, 129))
    secondary = _hex_to_rgb(colors[1] if len(colors) > 1 else "", (209, 250, 229))
    accent_glow = _mix(secondary, (255, 255, 255), 0.35)

    shot1, shot2, shot3 = _fetch_cinematic_scenes(
        prompt,
        width,
        height,
        primary,
        secondary,
        scene1_prompt=scene1_prompt,
        scene2_prompt=scene2_prompt,
        provider=provider,
    )

    scrim = _build_scrim(width, height)
    clean_title = _smart_truncate((title or brand_name or "Nouvelle publication").strip(), 62)
    clean_hook = _smart_truncate((hook or clean_title).strip(), 68)
    cta_label = _smart_truncate((cta or "Decouvrir maintenant").strip(), 32)
    brand_txt = _smart_truncate((brand_name or "BRAND").upper(), 22)
    pill_txt = _smart_truncate((pillar or "REEL").upper(), 16)

    title_scale = 0.050 if len(clean_title) <= 34 else 0.042
    hook_scale = 0.048 if len(clean_hook) <= 34 else 0.041
    fonts = {
        "brand": _load_font(max(16, int(width * 0.025)), bold=True),
        "pill": _load_font(max(14, int(width * 0.021)), bold=True),
        "hook": _load_font(max(24, int(width * hook_scale)), bold=True),
        "title": _load_font(max(24, int(width * title_scale)), bold=True),
        "sub": _load_font(max(17, int(width * 0.026)), bold=False),
        "cta": _load_font(max(17, int(width * 0.026)), bold=True),
    }

    wrapped_hook = textwrap.fill(clean_hook, width=20 if width < 900 else 28)
    wrapped_title = textwrap.fill(clean_title, width=20 if width < 900 else 28)

    total_frames = max(24, int(duration_seconds * fps))
    out_dir = Path(settings.media_dir) / (tenant_id or "default")
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = uuid.uuid4().hex
    video_path = out_dir / f"{stem}.mp4"
    poster_path = out_dir / f"{stem}_poster.png"

    margin = int(width * 0.07)
    fg = (255, 255, 255, 255) if _luminance(primary) < 165 else (15, 23, 42, 255)

    frames: list[Image.Image] = []
    for idx in range(total_frames):
        p = idx / max(1, total_frames - 1)

        # Acte 1 (0 -> 0.36) -> fondu (0.30..0.42) -> Acte 2 (0.36 -> 0.72) -> fondu (0.66..0.76) -> Acte 3 (0.72 -> 1.0)
        if p < 0.30:
            bg = _ken_burns_crop(shot1, width=width, height=height, t=p / 0.38, zoom_start=1.0, zoom_end=1.15, pan_dir=1)
        elif p <= 0.42:
            blend_t = _ease_in_out((p - 0.30) / 0.12)
            bg1 = _ken_burns_crop(shot1, width=width, height=height, t=p / 0.38, zoom_start=1.0, zoom_end=1.15, pan_dir=1)
            bg2 = _ken_burns_crop(shot2, width=width, height=height, t=(p - 0.30) / 0.44, zoom_start=1.02, zoom_end=1.18, pan_dir=-1)
            bg = Image.blend(bg1, bg2, blend_t)
        elif p < 0.66:
            bg = _ken_burns_crop(shot2, width=width, height=height, t=(p - 0.30) / 0.44, zoom_start=1.02, zoom_end=1.18, pan_dir=-1)
        elif p <= 0.76:
            blend_t = _ease_in_out((p - 0.66) / 0.10)
            bg2 = _ken_burns_crop(shot2, width=width, height=height, t=(p - 0.30) / 0.44, zoom_start=1.02, zoom_end=1.18, pan_dir=-1)
            bg = Image.blend(bg2, shot3, blend_t)
        else:
            bg = shot3.copy()

        # Ouverture cinematique douce sur les 8 premieres frames
        if p < 0.08:
            fade_dark = Image.new("RGB", (width, height), (8, 12, 22))
            bg = Image.blend(fade_dark, bg, _ease_out_cubic(p / 0.08))

        comp = Image.alpha_composite(bg.convert("RGBA"), scrim)

        # Halo de transition diagonale entre Acte 1 et Acte 2
        if 0.31 <= p <= 0.43:
            leak = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            ld = ImageDraw.Draw(leak)
            sweep_x = int(((p - 0.31) / 0.12) * (width * 1.4) - width * 0.2)
            ld.polygon(
                [(sweep_x, 0), (sweep_x + int(width * 0.22), 0), (sweep_x - int(width * 0.12), height), (sweep_x - int(width * 0.34), height)],
                fill=(*accent_glow, 48),
            )
            comp = Image.alpha_composite(comp, leak.filter(ImageFilter.GaussianBlur(radius=18)))

        # Particules lumineuses bokeh subtiles
        motes_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        _draw_bokeh_motes(motes_layer, p, width, height, accent_glow)
        comp = Image.alpha_composite(comp, motes_layer)

        draw = ImageDraw.Draw(comp)

        # Cadre editorial fin
        fpad = int(width * 0.032)
        draw.rectangle([fpad, fpad, width - fpad, height - fpad], outline=(255, 255, 255, 36), width=1)

        # En-tete marque verre depoli + pilier
        b_tb = draw.textbbox((0, 0), brand_txt, font=fonts["brand"])
        b_w = (b_tb[2] - b_tb[0]) + 48
        draw.rounded_rectangle([margin, margin, margin + b_w, margin + 38], radius=19, fill=(12, 18, 30, 155), outline=(255, 255, 255, 90), width=1)
        draw.ellipse([margin + 12, margin + 13, margin + 22, margin + 23], fill=(*primary, 255))
        draw.text((margin + 31, margin + 8), brand_txt, fill=(255, 255, 255, 245), font=fonts["brand"])

        p_tb = draw.textbbox((0, 0), pill_txt, font=fonts["pill"])
        p_w = (p_tb[2] - p_tb[0]) + 30
        draw.rounded_rectangle([width - margin - p_w, margin + 1, width - margin, margin + 35], radius=17, fill=(*primary, 230), outline=(255, 255, 255, 65), width=1)
        draw.text((width - margin - p_w + 15, margin + 7), pill_txt, fill=fg, font=fonts["pill"])

        bar_y = height - int(margin * 0.72)
        bottom_y = bar_y - 30

        if p < 0.38:
            # Acte 1 : Accroche / Hook anime depuis le bas
            local = _ease_out_cubic(min(1.0, p / 0.18))
            slide_y = int((1.0 - local) * 34)
            txt_alpha = int(255 * local)
            h_tb = draw.multiline_textbbox((0, 0), wrapped_hook, font=fonts["hook"], spacing=10)
            h_h = h_tb[3] - h_tb[1]
            accent_w = max(8, int(68 * local))
            draw.rounded_rectangle([margin, bottom_y - h_h - 18 + slide_y, margin + accent_w, bottom_y - h_h - 13 + slide_y], radius=3, fill=(*accent_glow, txt_alpha))
            _draw_text_with_shadow(comp, (margin, bottom_y - h_h + slide_y), wrapped_hook, font=fonts["hook"], fill=(255, 255, 255, txt_alpha), spacing=10)
            draw = ImageDraw.Draw(comp)

        elif p < 0.72:
            # Acte 2 : Titre principal + sous-ligne dynamique
            local = _ease_out_cubic(min(1.0, (p - 0.36) / 0.16))
            slide_y = int((1.0 - local) * 30)
            t_tb = draw.multiline_textbbox((0, 0), wrapped_title, font=fonts["title"], spacing=10)
            t_h = t_tb[3] - t_tb[1]
            line_w = max(12, int((width - 2 * margin) * 0.35 * local))
            draw.rounded_rectangle([margin, bottom_y - t_h - 18 + slide_y, margin + line_w, bottom_y - t_h - 13 + slide_y], radius=3, fill=(*primary, 255))
            _draw_text_with_shadow(comp, (margin, bottom_y - t_h + slide_y), wrapped_title, font=fonts["title"], fill=(255, 255, 255, 255), spacing=10)
            draw = ImageDraw.Draw(comp)

        else:
            # Acte 3 : Carte finale verre depoli centree + bouton CTA pulse
            local = _ease_out_cubic(min(1.0, (p - 0.70) / 0.16))
            # Carte finale proportionnee aux contenus
            t_tb = draw.multiline_textbbox((0, 0), wrapped_title, font=fonts["title"], spacing=10)
            t_h = t_tb[3] - t_tb[1]
            sub_txt = textwrap.fill(clean_hook, width=30) if clean_hook.lower() != clean_title.lower() else ""
            sub_h = 0
            if sub_txt:
                s_tb = draw.multiline_textbbox((0, 0), sub_txt, font=fonts["sub"], spacing=8)
                sub_h = (s_tb[3] - s_tb[1]) + 18

            card_w = width - 2 * margin
            card_h = min(int(height * 0.52), 205 + t_h + sub_h)
            cy0 = (height - card_h) // 2 + int((1.0 - local) * 24)
            cx0 = margin

            card_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            cd = ImageDraw.Draw(card_layer)
            cd.rounded_rectangle(
                [cx0, cy0, cx0 + card_w, cy0 + card_h],
                radius=28,
                fill=(15, 23, 42, int(192 * local)),
                outline=(255, 255, 255, int(78 * local)),
                width=2,
            )
            cd.rounded_rectangle([cx0 + 36, cy0 + 26, cx0 + 116, cy0 + 31], radius=3, fill=(*accent_glow, int(245 * local)))
            comp = Image.alpha_composite(comp, card_layer)
            draw = ImageDraw.Draw(comp)

            inner_x = cx0 + 36
            draw.text((inner_x, cy0 + 48), brand_txt, fill=(*accent_glow, int(235 * local)), font=fonts["brand"])
            _draw_text_with_shadow(
                comp,
                (inner_x, cy0 + 84),
                wrapped_title,
                font=fonts["title"],
                fill=(255, 255, 255, int(255 * local)),
                spacing=10,
                shadow_alpha=120,
            )
            if sub_txt:
                _draw_text_with_shadow(
                    comp,
                    (inner_x, cy0 + 84 + t_h + 16),
                    sub_txt,
                    font=fonts["sub"],
                    fill=(203, 213, 225, int(235 * local)),
                    spacing=8,
                    shadow_alpha=90,
                )
            draw = ImageDraw.Draw(comp)

            # Bouton CTA avec legere pulsation
            pulse_pad = int(4 * math.sin((p - 0.70) * math.pi * 6.0))
            c_tb = draw.textbbox((0, 0), cta_label, font=fonts["cta"])
            c_w = min(card_w - 72, (c_tb[2] - c_tb[0]) + 74) + pulse_pad
            cta_y = cy0 + card_h - 76
            draw.rounded_rectangle([inner_x, cta_y, inner_x + c_w, cta_y + 48], radius=24, fill=(*primary, int(248 * local)), outline=(255, 255, 255, int(90 * local)), width=1)
            draw.text((inner_x + 24, cta_y + 12), cta_label, fill=fg, font=fonts["cta"])
            _draw_arrow_chevron(draw, inner_x + c_w - 26, cta_y + 24, 13, fg, width=2)

        # Barre de progression fluide en bas
        bar_w = width - 2 * margin
        draw.rounded_rectangle([margin, bar_y, margin + bar_w, bar_y + 4], radius=2, fill=(255, 255, 255, 65))
        draw.rounded_rectangle([margin, bar_y, margin + max(8, int(bar_w * p)), bar_y + 4], radius=2, fill=(*accent_glow, 245))

        frames.append(comp.convert("RGB"))

    # Sauvegarder le poster PNG depuis l'acte 2 (photo nette + titre editorial)
    frames[int(len(frames) * 0.52)].save(poster_path, format="PNG")

    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        with tempfile.TemporaryDirectory() as tmp_dir:
            wav_path = Path(tmp_dir) / "ambient.wav"
            _synthesize_ambient_wav(wav_path, duration_seconds=total_frames / float(fps))
            cmd = [
                ffmpeg_bin,
                "-y",
                "-f", "rawvideo",
                "-vcodec", "rawvideo",
                "-pix_fmt", "rgb24",
                "-s", f"{width}x{height}",
                "-r", str(fps),
                "-i", "-",
                "-i", str(wav_path),
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "20",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "128k",
                "-shortest",
                "-movflags", "+faststart",
                str(video_path),
            ]
            raw_bytes = b"".join(fr.tobytes() for fr in frames)
            res = subprocess.run(cmd, input=raw_bytes, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=90)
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
