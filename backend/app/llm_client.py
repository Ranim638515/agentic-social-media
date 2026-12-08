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
]

# Memorise temporairement les modeles Groq ayant atteint leur plafond journalier (TPD)
_MODEL_COOLDOWN_UNTIL: dict[tuple[str, str], float] = {}


def _schema_skeleton(node: dict, defs: dict, depth: int = 0) -> object:
    """Convertit un schema JSON Pydantic en gabarit d'exemple concret (sans $defs ni properties)."""
    if not isinstance(node, dict) or depth > 5:
        return "<valeur>"
    if "$ref" in node:
        ref_name = str(node["$ref"]).rsplit("/", 1)[-1]
        return _schema_skeleton(defs.get(ref_name, {}), defs, depth + 1)
    if "anyOf" in node:
        non_null = [sub for sub in node["anyOf"] if sub.get("type") != "null"]
        if non_null:
            return _schema_skeleton(non_null[0], defs, depth)
    if "enum" in node and node["enum"]:
        return " | ".join(str(v) for v in node["enum"])

    t = node.get("type")
    if t == "object" or "properties" in node:
        props = node.get("properties") or {}
        return {k: _schema_skeleton(v, defs, depth + 1) for k, v in props.items()}
    if t == "array":
        items_node = node.get("items") or {"type": "string"}
        return [_schema_skeleton(items_node, defs, depth + 1)]
    if "default" in node and node["default"] not in (None, "", []):
        return node["default"]
    if t == "integer":
        return 1
    if t == "number":
        return 80.0
    if t == "boolean":
        return True
    desc = str(node.get("description") or "")
    if "YYYY-MM-DD" in desc:
        return "YYYY-MM-DD"
    return "<texte>"


class LLMError(RuntimeError):
    pass


def _parse_retry_after(resp) -> float:
    headers = getattr(resp, "headers", {}) or {}
    ra = headers.get("retry-after") or headers.get("Retry-After")
    if ra:
        try:
            return max(1.0, float(ra))
        except ValueError:
            pass
    text = getattr(resp, "text", "") or ""
    m = re.search(
        r"try again in\s+(?:(\d+)h)?(?:(\d+)m)?([0-9]+(?:\.[0-9]+)?)?s?",
        text,
        re.IGNORECASE,
    )
    if m and any(m.groups()):
        hours = float(m.group(1) or 0)
        mins = float(m.group(2) or 0)
        secs = float(m.group(3) or 0)
        total = hours * 3600.0 + mins * 60.0 + secs
        if total > 0:
            return total + 0.5
    return 5.0


def _try_ollama_fallback(system: str, user: str) -> str | None:
    """Bascule automatiquement vers Ollama local (ex. llama3.2) si Groq est sature."""
    import os

    candidates = []
    for raw_url in (
        settings.ollama_base_url,
        os.environ.get("OLLAMA_HOST"),
        "http://127.0.0.1:11435",
        "http://127.0.0.1:11434",
    ):
        u = (raw_url or "").strip().rstrip("/")
        if u and u not in candidates:
            if not u.startswith("http"):
                u = f"http://{u}"
            candidates.append(u)

    for base in candidates:
        try:
            tags = httpx.get(f"{base}/api/tags", timeout=2)
            if tags.status_code != 200:
                continue
            models = [m.get("name") for m in (tags.json().get("models") or []) if m.get("name")]
            if not models:
                continue
            chosen = next((m for m in models if "llama3.2" in m), models[0])
            r = httpx.post(
                f"{base}/api/chat",
                json={
                    "model": chosen,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                    "format": "json",
                    "stream": False,
                    "keep_alive": "30m",
                    "options": {"temperature": 0.3, "num_ctx": 3072, "num_predict": 1000},
                },
                timeout=max(180, settings.llm_timeout),
            )
            if r.status_code == 200:
                return r.json()["message"]["content"]
        except Exception:
            continue
    return None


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
            now_mono = time.monotonic()
            active_candidates = [
                m for m in candidates
                if _MODEL_COOLDOWN_UNTIL.get((settings.llm_api_key, m), 0.0) <= now_mono
            ]
            if not active_candidates and provider == "groq":
                ollama_out = _try_ollama_fallback(system, user)
                if ollama_out:
                    return ollama_out
                active_candidates = candidates
            candidates = active_candidates

            r = None
            use_json_mode = True
            idx = 0
            best_wait: tuple[float, int] | None = None
            exhausted_idxs: set[int] = set()
            user_msg = user
            max_attempts = max(8, len(candidates) * 4)
            for attempt in range(max_attempts):
                # Choisir le prochain modele non epuise sur la journee (TPD)
                if len(exhausted_idxs) >= len(candidates):
                    break
                while (idx % len(candidates)) in exhausted_idxs:
                    idx += 1
                cur_slot = idx % len(candidates)
                current_model = candidates[cur_slot]
                payload: dict = {
                    "model": current_model,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user_msg}],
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
                    if use_json_mode and ("json" in err_txt or "response_format" in err_txt):
                        use_json_mode = False
                        continue
                    if "context_length_exceeded" in err_txt or "reduce the length" in err_txt:
                        if provider == "groq" and len(exhausted_idxs) + 1 < len(candidates):
                            idx += 1
                            continue
                        if len(user_msg) > 3500:
                            user_msg = user_msg[:2200] + "\n...[tronque]...\n" + user_msg[-900:]
                            continue
                    if provider == "groq" and len(exhausted_idxs) + 1 < len(candidates):
                        idx += 1
                        continue
                if status_code == 413 and provider == "groq" and attempt < max_attempts - 1:
                    if len(user_msg) > 2800:
                        user_msg = user_msg[:1800] + "\n...[tronque]...\n" + user_msg[-700:]
                    if attempt + 1 < len(candidates) and len(exhausted_idxs) + 1 < len(candidates):
                        idx += 1
                        continue
                    wait_s = _parse_retry_after(r)
                    if wait_s <= 30.0:
                        time.sleep(wait_s)
                        continue
                    exhausted_idxs.add(cur_slot)
                    continue
                if status_code == 404 and provider == "groq":
                    exhausted_idxs.add(cur_slot)
                    if len(exhausted_idxs) < len(candidates):
                        idx += 1
                        continue
                if status_code == 429 and attempt < max_attempts - 1:
                    err_low = (getattr(r, "text", "") or "").lower()
                    wait_s = _parse_retry_after(r)
                    is_daily_tpd = ("tokens per day" in err_low) or wait_s > 30.0
                    if is_daily_tpd:
                        exhausted_idxs.add(cur_slot)
                        if not settings.llm_api_key.startswith("gsk_test"):
                            _MODEL_COOLDOWN_UNTIL[(settings.llm_api_key, current_model)] = (
                                time.monotonic() + min(wait_s, 1800.0)
                            )
                        if len(exhausted_idxs) < len(candidates):
                            idx += 1
                            continue
                        break
                    if best_wait is None or wait_s < best_wait[0]:
                        best_wait = (wait_s, cur_slot)
                    # Basculer d'abord vers un autre modele non epuise avant d'attendre
                    remaining = [i for i in range(len(candidates)) if i not in exhausted_idxs and i != cur_slot]
                    if provider == "groq" and remaining and attempt + 1 < len(candidates):
                        idx += 1
                        continue
                    sleep_s, target_idx = best_wait
                    time.sleep(min(30.0, sleep_s))
                    idx = target_idx
                    best_wait = None
                    continue
                break
            assert r is not None
            if getattr(r, "status_code", 200) in {413, 429} and provider == "groq":
                ollama_out = _try_ollama_fallback(system, user_msg)
                if ollama_out:
                    return ollama_out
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
            import os

            ollama_urls = []
            for raw_url in (
                settings.ollama_base_url,
                os.environ.get("OLLAMA_HOST"),
                "http://127.0.0.1:11435",
                "http://127.0.0.1:11434",
            ):
                u = (raw_url or "").strip().rstrip("/")
                if u:
                    if not u.startswith("http"):
                        u = f"http://{u}"
                    if u not in ollama_urls:
                        ollama_urls.append(u)

            last_err: Exception | None = None
            for base in ollama_urls:
                try:
                    r = httpx.post(
                        f"{base}/api/chat",
                        json={
                            "model": model,
                            "messages": [{"role": "system", "content": system},
                                         {"role": "user", "content": user}],
                            "format": "json",
                            "stream": False,
                            "keep_alive": "30m",
                            "options": {"temperature": 0.3, "num_ctx": 3072, "num_predict": 1000},
                        },
                        timeout=max(180, settings.llm_timeout),
                    )
                    r.raise_for_status()
                    return r.json()["message"]["content"]
                except httpx.ConnectError as exc:
                    last_err = exc
                    continue
            if last_err is not None:
                raise last_err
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


def ask_json(system: str, user: str, model: type[T], retries: int = 2) -> T:
    """Demande une reponse JSON concrete et la valide avec un modele Pydantic."""
    raw_schema = model.model_json_schema()
    skeleton = _schema_skeleton(raw_schema, raw_schema.get("$defs") or {})
    example_json = json.dumps(skeleton, ensure_ascii=False, separators=(",", ":"))
    full_system = (
        f"{system}\n\n"
        "Reponds UNIQUEMENT avec un objet JSON de valeurs concretes et reelles (aucun texte autour). "
        f"Remplis exactement cette structure :\n{example_json}"
    )
    prompt, last = user, None
    for _ in range(retries + 1):
        raw = complete(full_system, prompt)
        try:
            extracted = _extract_json(raw)
            parsed = json.loads(extracted)
            if isinstance(parsed, dict) and ("$defs" in parsed or ("properties" in parsed and "required" in parsed)):
                raise ValueError("Tu as renvoye un schema JSON ($defs/properties) au lieu d'un objet de donnees reelles.")
            return model.model_validate(parsed)
        except ValueError as e:  # inclut json.JSONDecodeError et pydantic.ValidationError
            last = e
            base_user = user if len(user) <= 6500 else (user[:4500] + "\n...[tronque]...\n" + user[-1500:])
            prompt = (
                f"{base_user}\n\n"
                f"Ta reponse precedente etait invalide ({str(e)[:280]}). "
                "Remplis uniquement les champs avec des valeurs concretes en JSON valide, sans '$defs' ni 'properties'."
            )
    raise LLMError(f"Reponse JSON invalide apres {retries + 1} essais : {str(last)[:300]}")