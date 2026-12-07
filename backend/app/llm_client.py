"""client IA commun a tous les agents .Pour changer de fournisseur ou de modele on ne modifie que le fichier .env ( ou ce fichier .)"""
import json
import re
from typing import TypeVar

import httpx
from pydantic import BaseModel

from app.config import settings

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    pass


def complete(system: str, user: str) -> str:
    """Appelle le fournisseur et renvoie le texte de la reponse (JSON attendu)."""
    provider = settings.llm_provider.lower()
    model = settings.llm_model or ("llama-3.3-70b-versatile" if provider == "groq" else "")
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
            r = httpx.post(
                endpoint,
                headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                json={
                    "model": model,
                    "messages": [{"role": "system", "content": system},
                                 {"role": "user", "content": user}],
                    "response_format": {"type": "json_object"},
                },
                timeout=settings.llm_timeout,
            )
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
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    start, end = text.find("{"), text.rfind("}")
    return text[start:end + 1] if start != -1 and end != -1 else text


def ask_json(system: str, user: str, model: type[T], retries: int = 1) -> T:
    """Demande une reponse JSON et la valide avec un modele Pydantic.
    En cas de JSON invalide, redemande une fois en indiquant l'erreur."""
    schema = json.dumps(model.model_json_schema(), ensure_ascii=False)
    full_system = (f"{system}\n\nReponds UNIQUEMENT avec un objet JSON valide, sans texte autour, "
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