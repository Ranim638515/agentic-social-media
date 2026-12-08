"""Client HTTP pour serveur ComfyUI distant (Kaggle T4 x2 / Google Colab via tunnel cloudflared)."""
import random
import time
import urllib.parse

import httpx

from app.config import settings


def get_comfyui_base_url() -> str:
    url = (settings.comfyui_url or "").strip().rstrip("/")
    if not url:
        raise RuntimeError("COMFYUI_URL manquant dans .env (collez l'URL trycloudflare.com de Kaggle)")
    return url


def fetch_object_info(base_url: str, node_name: str = "") -> dict:
    suffix = f"/{urllib.parse.quote(node_name)}" if node_name else ""
    resp = httpx.get(f"{base_url}/object_info{suffix}", timeout=12, follow_redirects=True)
    resp.raise_for_status()
    return resp.json()


def pick_checkpoint(
    base_url: str,
    *,
    configured: str = "",
    prefer_keywords: tuple[str, ...] = (),
    exclude_keywords: tuple[str, ...] = (),
) -> str:
    """Detecte automatiquement le checkpoint disponible sur le serveur ComfyUI."""
    if configured.strip():
        return configured.strip()

    info = fetch_object_info(base_url, "CheckpointLoaderSimple")
    ckpts: list[str] = (
        info.get("CheckpointLoaderSimple", {})
        .get("input", {})
        .get("required", {})
        .get("ckpt_name", [[]])[0]
    ) or []
    filtered = [
        c for c in ckpts
        if not any(ex in c.lower() for ex in exclude_keywords)
    ] or ckpts
    for kw in prefer_keywords:
        for c in filtered:
            if kw in c.lower():
                return c
    if not filtered:
        raise RuntimeError("Aucun modele checkpoint trouve dans ComfyUI (/models/checkpoints)")
    return filtered[0]


def pick_clip_model(base_url: str, prefer_keywords: tuple[str, ...] = ("t5",)) -> str:
    info = fetch_object_info(base_url, "CLIPLoader")
    clips: list[str] = (
        info.get("CLIPLoader", {})
        .get("input", {})
        .get("required", {})
        .get("clip_name", [[]])[0]
    ) or []
    for kw in prefer_keywords:
        for c in clips:
            if kw in c.lower():
                return c
    if not clips:
        raise RuntimeError("Aucun modele CLIP/T5 trouve dans ComfyUI (/models/text_encoders ou /models/clip)")
    return clips[0]


def submit_and_wait(base_url: str, workflow: dict, poll_timeout: int = 240) -> dict:
    """Envoie un workflow a ComfyUI (/prompt) et attend les sorties (/history)."""
    submit = httpx.post(
        f"{base_url}/prompt",
        json={"prompt": workflow, "client_id": "agentic-social-media"},
        timeout=30,
        follow_redirects=True,
    )
    if submit.status_code >= 400:
        raise RuntimeError(f"Erreur ComfyUI /prompt ({submit.status_code}) : {submit.text[:300]}")
    prompt_id = submit.json().get("prompt_id")
    if not prompt_id:
        raise RuntimeError("Reponse ComfyUI sans prompt_id")

    deadline = time.time() + poll_timeout
    while time.time() < deadline:
        hist = httpx.get(f"{base_url}/history/{prompt_id}", timeout=20, follow_redirects=True)
        if hist.status_code == 200:
            data = hist.json()
            entry = data.get(prompt_id)
            if entry:
                status_info = entry.get("status") or {}
                if status_info.get("status_str") == "error":
                    raise RuntimeError(f"Erreur execution ComfyUI : {str(status_info)[:280]}")
                outputs = entry.get("outputs") or {}
                if outputs:
                    return outputs
        time.sleep(2.0)

    raise TimeoutError("Delai d'attente depasse pour la generation ComfyUI sur Kaggle")


def download_output(base_url: str, file_meta: dict) -> bytes:
    resp = httpx.get(
        f"{base_url}/view",
        params={
            "filename": file_meta["filename"],
            "subfolder": file_meta.get("subfolder", ""),
            "type": file_meta.get("type", "output"),
        },
        timeout=90,
        follow_redirects=True,
    )
    resp.raise_for_status()
    return resp.content


def build_image_workflow(ckpt_name: str, prompt: str, width: int, height: int, seed: int | None = None) -> dict:
    """Construit un graphe ComfyUI standard compatible avec tout checkpoint SDXL/SD1.5."""
    s = seed if seed is not None else random.randint(1, 2_000_000_000)
    is_turbo = any(k in ckpt_name.lower() for k in ("turbo", "lightning", "lcm"))
    steps = 6 if is_turbo else 22
    cfg = 1.8 if is_turbo else 7.0
    sampler = "euler_ancestral" if is_turbo else "dpmpp_2m"
    scheduler = "normal" if is_turbo else "karras"

    # Multiples de 8 bornes a 1024 pour rapidite sur T4
    scale = min(1.0, 1024.0 / max(width, height))
    w = max(512, int((width * scale) // 8) * 8)
    h = max(512, int((height * scale) // 8) * 8)

    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt_name}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt[:700], "clip": ["1", 1]}},
        "3": {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "text": "text, watermark, logo, cartoon, anime, blurry, low quality, deformed, distorted face",
                "clip": ["1", 1],
            },
        },
        "4": {"class_type": "EmptyLatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
        "5": {
            "class_type": "KSampler",
            "inputs": {
                "seed": s,
                "steps": steps,
                "cfg": cfg,
                "sampler_name": sampler,
                "scheduler": scheduler,
                "denoise": 1.0,
                "model": ["1", 0],
                "positive": ["2", 0],
                "negative": ["3", 0],
                "latent_image": ["4", 0],
            },
        },
        "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
        "7": {"class_type": "SaveImage", "inputs": {"filename_prefix": "social_ai", "images": ["6", 0]}},
    }


def build_ltx_video_workflow(
    ltx_ckpt: str,
    clip_name: str,
    prompt: str,
    width: int,
    height: int,
    length: int = 73,
    seed: int | None = None,
) -> dict:
    """Construit un workflow LTX-Video 2B natif ComfyUI (sortie MP4)."""
    s = seed if seed is not None else random.randint(1, 2_000_000_000)
    # LTX-Video exige multiples de 32 ; resolution agile pour T4 16Go
    vw = 512 if width <= height else 768
    vh = 768 if width < height else (512 if width > height else 512)
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ltx_ckpt}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": clip_name, "type": "ltxv"}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": f"Cinematic commercial video, {prompt[:500]}", "clip": ["2", 0]}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": "low quality, worst quality, deformed, jittery, text, watermark", "clip": ["2", 0]}},
        "5": {"class_type": "LTXVConditioning", "inputs": {"positive": ["3", 0], "negative": ["4", 0], "frame_rate": 24.0}},
        "6": {"class_type": "EmptyLTXVLatentVideo", "inputs": {"width": vw, "height": vh, "length": length, "batch_size": 1}},
        "7": {"class_type": "LTXVScheduler", "inputs": {"steps": 20, "max_shift": 2.05, "base_shift": 0.95, "stretch": True, "terminal": 0.1, "latent": ["6", 0]}},
        "8": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "9": {"class_type": "CFGGuider", "inputs": {"model": ["1", 0], "positive": ["5", 0], "negative": ["5", 1], "cfg": 3.0}},
        "10": {"class_type": "RandomNoise", "inputs": {"noise_seed": s}},
        "11": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["10", 0], "guider": ["9", 0], "sampler": ["8", 0], "sigmas": ["7", 0], "latent_image": ["6", 0]}},
        "12": {"class_type": "VAEDecode", "inputs": {"samples": ["11", 0], "vae": ["1", 2]}},
        "13": {"class_type": "CreateVideo", "inputs": {"images": ["12", 0], "fps": 24.0}},
        "14": {"class_type": "SaveVideo", "inputs": {"video": ["13", 0], "filename_prefix": "social_ai_video", "format": "mp4", "codec": "h264"}},
    }
