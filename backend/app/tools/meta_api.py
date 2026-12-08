"""Client Meta Graph API (Instagram & Facebook) avec support upload binaire local et decouverte de Pages."""
import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path

import httpx

from app.config import settings


def _graph_base() -> str:
    version = (settings.meta_graph_version or "v21.0").strip("/")
    return f"https://graph.facebook.com/{version}"


def _graph_video_base() -> str:
    version = (settings.meta_graph_version or "v21.0").strip("/")
    return f"https://graph-video.facebook.com/{version}"


def _is_sandbox(access_token: str) -> bool:
    return settings.meta_mock_mode or not access_token or access_token.startswith("test_")


def _clean_meta_token(raw_token: str) -> str:
    """Nettoie un token Meta copie-colle (guillemets, 'Bearer ', retours a la ligne ou espaces)."""
    tok = (raw_token or "").strip().strip('"').strip("'").strip()
    if tok.lower().startswith("bearer "):
        tok = tok[7:].strip()
    return "".join(tok.split())


def _extract_meta_error(resp: httpx.Response) -> str:
    try:
        payload = resp.json()
        err = payload.get("error") or {}
        if isinstance(err, dict) and err.get("message"):
            code = err.get("code")
            sub = err.get("error_subcode")
            suffix = f" (code={code}" + (f", subcode={sub}" if sub else "") + ")" if code else ""
            if code == 190:
                return (
                    f"Meta Graph API : {err['message']}{suffix}. "
                    "Le token est invalide, expire, tronque ou modifie : recopiez le token EAA... complet "
                    "sans guillemets ni espaces depuis Meta Graph API Explorer."
                )
            return f"Meta Graph API : {err['message']}{suffix}"
    except Exception:
        pass
    return f"Meta Graph API HTTP {resp.status_code} : {resp.text[:300]}"


def _resolve_local_media_file(url_or_path: str) -> Path | None:
    raw = (url_or_path or "").strip()
    if not raw or raw.startswith("http://") or raw.startswith("https://"):
        return None
    rel = raw.lstrip("/")
    if rel.startswith("media/"):
        rel = rel[len("media/"):]
    candidate = Path(settings.media_dir) / rel
    if candidate.is_file():
        return candidate
    direct = Path(raw)
    return direct if direct.is_file() else None


def check_user_token_permissions(access_token: str) -> set[str]:
    """Retourne les permissions accordees sur un User Token Meta (vide si Page Token)."""
    token = _clean_meta_token(access_token)
    if not token or _is_sandbox(token):
        return set()
    try:
        resp = httpx.get(
            f"{_graph_base()}/me/permissions",
            params={"access_token": token},
            timeout=12,
        )
        if resp.status_code != 200:
            return set()
        data = resp.json().get("data")
        if not isinstance(data, list):
            return set()
        return {
            str(p.get("permission"))
            for p in data
            if p.get("status") == "granted" and p.get("permission")
        }
    except Exception:
        return set()


def discover_facebook_pages(access_token: str) -> list[dict]:
    """Recupere la liste des Pages Facebook gerees par un User Token (ou la Page d'un Page Token)."""
    token = _clean_meta_token(access_token)
    if not token:
        raise ValueError("Access Token Meta manquant")

    base = _graph_base()
    pages: list[dict] = []

    resp = httpx.get(
        f"{base}/me/accounts",
        params={
            "fields": "id,name,category,access_token,instagram_business_account{id,username}",
            "access_token": token,
        },
        timeout=20,
    )
    if resp.status_code == 200:
        for row in resp.json().get("data") or []:
            ig = row.get("instagram_business_account") or {}
            pages.append(
                {
                    "id": str(row.get("id") or ""),
                    "name": str(row.get("name") or "Page Facebook"),
                    "category": str(row.get("category") or ""),
                    "page_access_token": str(row.get("access_token") or token),
                    "instagram_business_id": str(ig.get("id") or ""),
                    "instagram_username": str(ig.get("username") or ""),
                }
            )
        if pages:
            return pages

    # Si le token est deja un Page Access Token, /me retourne directement la Page
    me_resp = httpx.get(
        f"{base}/me",
        params={"fields": "id,name,category", "access_token": token},
        timeout=20,
    )
    if me_resp.status_code >= 400:
        raise RuntimeError(_extract_meta_error(me_resp if resp.status_code >= 400 else resp))

    me = me_resp.json()
    if me.get("id"):
        return [
            {
                "id": str(me["id"]),
                "name": str(me.get("name") or f"Page {me['id']}"),
                "category": str(me.get("category") or ""),
                "page_access_token": token,
                "instagram_business_id": "",
                "instagram_username": "",
            }
        ]
    raise RuntimeError("Aucune Page Facebook trouvee pour ce token (verifiez la permission pages_show_list).")


def verify_meta_account(*, platform: str, external_id: str, access_token: str) -> dict:
    """Verifie en direct la validite d'une Page Facebook ou d'un compte Instagram Business."""
    clean_token = _clean_meta_token(access_token)
    if _is_sandbox(clean_token):
        return {
            "ok": True,
            "sandbox": True,
            "id": external_id,
            "name": f"Sandbox ({platform})",
            "message": "Mode simulation actif (META_MOCK_MODE=true ou token de test).",
        }

    base = _graph_base()
    fields = "id,name" if platform == "facebook" else "id,username"
    resp = httpx.get(
        f"{base}/{external_id}",
        params={"fields": fields, "access_token": clean_token},
        timeout=20,
    )
    if resp.status_code >= 400:
        raise RuntimeError(_extract_meta_error(resp))
    data = resp.json()

    perm_note = "Connexion Meta Graph API validee en direct."
    if platform == "facebook":
        perm_resp = httpx.get(
            f"{base}/me/permissions",
            params={"access_token": clean_token},
            timeout=15,
        )
        if perm_resp.status_code == 200:
            perm_data = perm_resp.json().get("data")
            if isinstance(perm_data, list):
                granted = {
                    p.get("permission")
                    for p in perm_data
                    if p.get("status") == "granted"
                }
                missing = [p for p in ("pages_manage_posts", "pages_read_engagement") if p not in granted]
                if missing:
                    if "publish_video" in granted and "pages_read_engagement" in granted:
                        perm_note = (
                            "Connexion validee pour l'envoi VIDEO MP4 (publish_video + pages_read_engagement actives ; "
                            "ajoutez pages_manage_posts pour textes/images)."
                        )
                    else:
                        raise RuntimeError(
                            f"Page reconnue, mais permission(s) manquante(s) : {', '.join(missing)}. "
                            "Ajoutez pages_manage_posts et pages_read_engagement dans Graph API Explorer puis regenerez le token."
                        )
                else:
                    perm_note = "Connexion validee (pages_manage_posts + pages_read_engagement actives)."
        else:
            # Si c'est deja un Page Access Token, verifier l'acces lecture/ecriture du feed
            feed_resp = httpx.get(
                f"{base}/{external_id}/feed",
                params={"limit": 1, "access_token": clean_token},
                timeout=15,
            )
            if feed_resp.status_code >= 400:
                raise RuntimeError(
                    "Page reconnue, mais ce Page Token n'a pas les permissions pages_read_engagement / pages_manage_posts "
                    f"({feed_resp.json().get('error', {}).get('message', 'acces refuse')}). "
                    "Ajoutez ces permissions dans Graph API Explorer avant de cliquer sur Generate Access Token."
                )
            perm_note = "Page Token valide avec acces feed actif."

    return {
        "ok": True,
        "sandbox": False,
        "id": str(data.get("id") or external_id),
        "name": str(data.get("name") or data.get("username") or external_id),
        "message": perm_note,
    }


def publish_to_facebook(
    *,
    page_id: str,
    access_token: str,
    message: str,
    image_url: str = "",
    video_url: str = "",
    media_type: str = "image",
) -> dict:
    """Publie un post (texte, photo locale/URL ou video locale/URL) sur une Page Facebook via Meta Graph API."""
    if _is_sandbox(access_token):
        if page_id == "force_error":
            raise RuntimeError("Erreur simulee Meta Facebook : permissions insuffisantes")
        return {
            "id": f"fb_mock_{uuid.uuid4().hex[:12]}",
            "published_at": datetime.now(timezone.utc).isoformat(),
            "sandbox": True,
        }

    base = _graph_base()
    vid_exts = (".mp4", ".mov", ".m4v", ".webm")
    is_video = (
        media_type == "video"
        or bool(video_url)
        or (image_url or "").lower().split("?")[0].endswith(vid_exts)
    )
    vid_src = video_url or (image_url if is_video else "")
    local_vid = _resolve_local_media_file(vid_src) if is_video else None
    local_img = _resolve_local_media_file(image_url) if not is_video else None

    if is_video and vid_src and vid_src.startswith("http"):
        resp = httpx.post(
            f"{base}/{page_id}/videos",
            data={"file_url": vid_src, "description": message, "access_token": access_token},
            timeout=90,
        )
    elif is_video and local_vid is not None:
        ext = local_vid.suffix.lower()
        vid_mime = "video/quicktime" if ext == ".mov" else ("video/webm" if ext == ".webm" else "video/mp4")
        with local_vid.open("rb") as fh:
            resp = httpx.post(
                f"{_graph_video_base()}/{page_id}/videos",
                data={"description": message, "access_token": access_token},
                files={"source": (local_vid.name, fh, vid_mime)},
                timeout=180,
            )
    elif image_url and image_url.startswith("http"):
        resp = httpx.post(
            f"{base}/{page_id}/photos",
            data={"url": image_url, "caption": message, "access_token": access_token},
            timeout=30,
        )
    elif local_img is not None:
        mime = "image/jpeg" if local_img.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
        with local_img.open("rb") as fh:
            resp = httpx.post(
                f"{base}/{page_id}/photos",
                data={"caption": message, "access_token": access_token},
                files={"source": (local_img.name, fh, mime)},
                timeout=60,
            )
    else:
        resp = httpx.post(
            f"{base}/{page_id}/feed",
            data={"message": message, "access_token": access_token},
            timeout=30,
        )
    if resp.status_code >= 400:
        raise RuntimeError(_extract_meta_error(resp))
    data = resp.json()
    return {
        "id": str(data.get("post_id") or data.get("id") or ""),
        "published_at": datetime.now(timezone.utc).isoformat(),
        "sandbox": False,
    }


def publish_to_instagram(
    *,
    ig_user_id: str,
    access_token: str,
    caption: str,
    image_url: str = "",
    video_url: str = "",
    media_type: str = "image",
) -> dict:
    """Publie une image ou un Reel video sur un compte professionnel Instagram."""
    if _is_sandbox(access_token):
        if ig_user_id == "force_error":
            raise RuntimeError("Erreur simulee Meta Instagram : container rejete")
        return {
            "id": f"ig_mock_{uuid.uuid4().hex[:12]}",
            "published_at": datetime.now(timezone.utc).isoformat(),
            "sandbox": True,
        }

    base = _graph_base()
    if media_type == "video":
        if not video_url or not video_url.startswith("http"):
            raise ValueError("Instagram Reels API exige une URL publique HTTP(S) pour la video")
        payload = {
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "access_token": access_token,
        }
    else:
        if not image_url or not image_url.startswith("http"):
            raise ValueError("Instagram Graph API exige une URL publique HTTP(S) pour le visuel")
        payload = {"image_url": image_url, "caption": caption, "access_token": access_token}

    container_resp = httpx.post(
        f"{base}/{ig_user_id}/media",
        data=payload,
        timeout=60,
    )
    container_resp.raise_for_status()
    creation_id = container_resp.json()["id"]

    publish_resp = httpx.post(
        f"{base}/{ig_user_id}/media_publish",
        data={"creation_id": creation_id, "access_token": access_token},
        timeout=30,
    )
    publish_resp.raise_for_status()
    return {
        "id": str(publish_resp.json().get("id") or ""),
        "published_at": datetime.now(timezone.utc).isoformat(),
        "sandbox": False,
    }


def fetch_post_insights(
    *,
    platform: str,
    external_post_id: str,
    access_token: str = "",
) -> dict:
    """Recupere les statistiques d'une publication (ou valeurs deterministes en mode sandbox)."""
    if _is_sandbox(access_token):
        seed = int(hashlib.sha256(f"{platform}:{external_post_id}".encode()).hexdigest()[:8], 16)
        reach = 450 + (seed % 1800)
        impressions = reach + 120 + (seed % 500)
        likes = 25 + (seed % 160)
        comments = 3 + (seed % 28)
        shares = 2 + (seed % 20)
        saves = (5 + (seed % 35)) if platform == "instagram" else 0
        clicks = (8 + (seed % 45)) if platform == "facebook" else 0
        unavailable = ["clicks"] if platform == "instagram" else ["saves"]
        return {
            "reach": reach,
            "impressions": impressions,
            "likes": likes,
            "comments": comments,
            "shares": shares,
            "saves": saves,
            "clicks": clicks,
            "unavailable_metrics": unavailable,
        }

    base = _graph_base()
    metrics_list = (
        "reach,impressions,saved,likes,comments,shares"
        if platform == "instagram"
        else "post_impressions,post_impressions_unique,post_clicks,post_reactions_by_type_total"
    )
    resp = httpx.get(
        f"{base}/{external_post_id}/insights",
        params={"metric": metrics_list, "access_token": access_token},
        timeout=30,
    )
    if resp.status_code >= 400:
        # Certains types de comptes/posts n'exposent pas toutes les metriques Insights
        return {
            "reach": 0,
            "impressions": 0,
            "likes": 0,
            "comments": 0,
            "shares": 0,
            "saves": 0,
            "clicks": 0,
            "unavailable_metrics": metrics_list.split(","),
        }

    raw_data = resp.json().get("data", [])
    parsed = {item.get("name"): (item.get("values") or [{}])[0].get("value", 0) for item in raw_data}
    return {
        "reach": int(parsed.get("reach") or parsed.get("post_impressions_unique") or 0),
        "impressions": int(parsed.get("impressions") or parsed.get("post_impressions") or 0),
        "likes": int(parsed.get("likes") or 0),
        "comments": int(parsed.get("comments") or 0),
        "shares": int(parsed.get("shares") or 0),
        "saves": int(parsed.get("saved") or 0),
        "clicks": int(parsed.get("post_clicks") or 0),
        "unavailable_metrics": [],
    }
