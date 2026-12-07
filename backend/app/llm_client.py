"""client IA commun a tous les agents .Pour changer de fournisseur ou de modele on ne modifie que le fichier .env ( ou ce fichier .)"""
import json
import re
import time
from typing import TypeVar

import httpx
from pydantic import BaseModel

from app.config import settings

T = TypeVar("T", bound=BaseModel)
GROQ_FALLBACK_MODELS = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "allam-2-7b",
    "qwen/qwen3.8-27b",
]


class LLMError(RuntimeError):
    pass


def _parse_retry_after(resp) -> float:
    headers = getattr(resp, "headers", {}) or {}
    ra = headers.get("retry-after") or headers.get("Retry-After")
    if ra:
        try:
            return min(40.0, max(1.0, float(ra)))
        except ValueError:
            pass
    text = getattr(resp, "text", "") or ""
    m = re.search(r"try again in\s+([0-9]+(?:\.[0-9]+)?)s", text, re.IGNORECASE)
    if m:
        return min(40.0, max(1.0, float(m.group(1)) + 0.5))
    return 5.0


def complete(system: str, user: str) -> str:
    """Appelle le fournisseur et renvoie le texte de la reponse (JSON attendu)."""
    provider = settings.llm_provider.lower()
    model = settings.llm_model or ("openai/gpt-oss-120b" if provider == "groq" else "")
    if provider != "ollama" and not settings.llm_api_key:
        raise LLMError("LLM_API_KEY est vide dans le fichier .env")
    if not model:
        raise LLMError("LLM_MODEL est vide dans le fichier .env")
    try:
        if provider in {"openai", "groq"}:
            endpoint = (
                "https://api.groq.com/openai/v1/chat/completions"
                if provider == "groq"
                else "https://api.openai.com/v1/chat/completions"
            )
            candidates = (
                [model] + [m for m in GROQ_FALLBACK_MODELS if m != model]
                if provider == "groq"
                else [model]
            )
            r = None
            use_json_mode = True
            idx = 0
            best_wait: tuple[float, int] | None = None
            max_attempts = max(4, len(candidates) + 2)
            for attempt in range(max_attempts):
                current_model = candidates[idx % len(candidates)]
                payload: dict = {
                    "model": current_model,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                }
                if use_json_mode:
                    payload["response_format"] = {"type": "json_object"}
                r = httpx.post(
                    endpoint,
                    headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                    json=payload,
                    timeout=settings.llm_timeout,
                )
                status_code = getattr(r, "status_code", 200)
                if status_code == 400 and attempt < max_attempts - 1:
                    err_txt = (getattr(r, "text", "") or "").lower()
                    if "json" in err_txt or "response_format" in err_txt:
                        use_json_mode = False
                        continue
                if status_code == 404 and provider == "groq" and attempt + 1 < len(candidates):
                    idx += 1
                    continue
                if status_code == 429 and attempt < max_attempts - 1:
                    wait_s = _parse_retry_after(r)
                    if best_wait is None or wait_s < best_wait[0]:
                        best_wait = (wait_s, idx % len(candidates))
                    # Premier tour : basculer sans attendre vers les autres modeles Groq disponibles
                    if provider == "groq" and attempt + 1 < len(candidates):
                        idx += 1
                        continue
                    # Sinon attendre le delai le plus court observe et relancer ce modele
                    sleep_s, target_idx = best_wait
                    time.sleep(sleep_s)
                    idx = target_idx
                    best_wait = None
                    continue
                break
            assert r is not None
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        if provider == "gemini":
            r = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": settings.llm_api_key},
                json={
                    "systemInstruction": {"parts": [{"text": system}]},
                    "contents": [{"role": "user", "parts": [{"text": user}]}],
                    "generationConfig": {"responseMimeType": "application/json"},
                },
                timeout=settings.llm_timeout,
            )
            r.raise_for_status()
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
        if provider == "ollama":
            r = httpx.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/chat",
                json={
                    "model": model,
                    "messages": [{"role": "system", "content": system},
                                 {"role": "user", "content": user}],
                    "format": "json",
                    "stream": False,
                },
                timeout=settings.llm_timeout,
            )
            r.raise_for_status()
            return r.json()["message"]["content"]
    except httpx.HTTPStatusError as e:
        raise LLMError(f"Erreur du fournisseur ({e.response.status_code}) : {e.response.text[:300]}")
    except httpx.HTTPError as e:
        raise LLMError(f"Connexion impossible au fournisseur : {e}")
    raise LLMError(f"LLM_PROVIDER inconnu : {settings.llm_provider} (openai, groq, gemini ou ollama)")


def _extract_json(text: str) -> str:
    text = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    return text[start:end + 1] if start != -1 and end != -1 else text


def ask_json(system: str, user: str, model: type[T], retries: int = 1) -> T:
    """Demande une reponse JSON et la valide avec un modele Pydantic.
    En cas de JSON invalide, redemande une fois en indiquant l'erreur."""
    schema = json.dumps(model.model_json_schema(), ensure_ascii=False, separators=(",", ":"))
    full_system = (f"{system}\n\nReponds UNIQUEMENT avec un objet JSON valide et concis, sans texte autour, "
                   f"conforme a ce schema JSON :\n{schema}")
    prompt, last = user, None
    for _ in range(retries + 1):
        raw = complete(full_system, prompt)
        try:
            return model.model_validate_json(_extract_json(raw))
        except ValueError as e:  # inclut pydantic.ValidationError
            last = e
            prompt = (f"{user}\n\nTa reponse precedente etait invalide ({str(e)[:400]}). "
                      "Corrige-la et renvoie uniquement le JSON.")
    raise LLMError(f"Reponse JSON invalide apres {retries + 1} essais : {str(last)[:300]}")