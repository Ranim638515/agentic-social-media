"""Client Meta Graph API (Instagram & Facebook) avec mode sandbox/test."""
import hashlib
import uuid
from datetime import datetime, timezone

import httpx

from app.config import settings


def _graph_base() -> str:
    version = (settings.meta_graph_version or "v21.0").strip("/")
    return f"https://graph.facebook.com/{version}"


def _is_sandbox(access_token: str) -> bool:
    return settings.meta_mock_mode or not access_token or access_token.startswith("test_")


def publish_to_facebook(
    *,
    page_id: str,
    access_token: str,
    message: str,
    image_url: str = "",
    video_url: str = "",
    media_type: str = "image",
) -> dict:
    """Publie un post (texte, photo ou video) sur une Page Facebook via Meta Graph API."""
    if _is_sandbox(access_token):
        if page_id == "force_error":
            raise RuntimeError("Erreur simulee Meta Facebook : permissions insuffisantes")
        return {
            "id": f"fb_mock_{uuid.uuid4().hex[:12]}",
            "published_at": datetime.now(timezone.utc).isoformat(),
            "sandbox": True,
        }

    base = _graph_base()
    if media_type == "video" and video_url and video_url.startswith("http"):
        resp = httpx.post(
            f"{base}/{page_id}/videos",
            data={"file_url": video_url, "description": message, "access_token": access_token},
            timeout=60,
        )
    elif image_url and image_url.startswith("http"):
        resp = httpx.post(
            f"{base}/{page_id}/photos",
            data={"url": image_url, "caption": message, "access_token": access_token},
            timeout=30,
        )
    else:
        resp = httpx.post(
            f"{base}/{page_id}/feed",
            data={"message": message, "access_token": access_token},
            timeout=30,
        )
    resp.raise_for_status()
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
