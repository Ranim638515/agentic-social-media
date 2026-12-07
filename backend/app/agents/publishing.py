from datetime import datetime, timezone

from app.schemas import PlatformPublicationResult, PublicationResults
from app.state import PostState
from app.tools.meta_api import publish_to_facebook, publish_to_instagram


def _format_caption(post_draft: dict) -> str:
    parts = []
    if post_draft.get("hook"):
        parts.append(post_draft["hook"].strip())
    if post_draft.get("caption"):
        parts.append(post_draft["caption"].strip())
    if post_draft.get("cta"):
        parts.append(post_draft["cta"].strip())
    hashtags = post_draft.get("hashtags") or []
    if hashtags:
        parts.append(" ".join(hashtags))
    return "\n\n".join(p for p in parts if p)


def publishing(state: PostState) -> dict:
    """Agent 8 (Emna) : publie les contenus approuves via Meta."""
    approval_status = (state.get("approval_status") or "").strip().lower()
    if approval_status not in {"approved", "edited"}:
        raise PermissionError(
            f"Publication refusee : approval_status='{approval_status}' (approbation humaine requise)"
        )

    approved_version = state.get("approved_version")
    if approved_version is None or int(approved_version) < 1:
        raise PermissionError("Publication refusee : approved_version manquant ou invalide")

    post_draft = state.get("post_draft") or {}
    if not post_draft:
        raise ValueError("post_draft est vide : rien a publier")

    visual_asset = state.get("visual_asset") or {}
    image_url = visual_asset.get("image_url") or ""
    video_url = visual_asset.get("video_url") or ""
    media_type = visual_asset.get("media_type") or ("video" if video_url else "image")
    message = _format_caption(post_draft)

    platforms = state.get("target_platforms") or [post_draft.get("platform") or "instagram"]
    accounts = state.get("social_accounts") or {}  # optionnel : {platform: {external_id, access_token}}

    scheduled_at = (state.get("scheduled_at") or "").strip()
    now_iso = datetime.now(timezone.utc).isoformat()
    results: list[PlatformPublicationResult] = []

    for plat in platforms:
        platform = plat.strip().lower()
        if platform not in {"instagram", "facebook"}:
            results.append(
                PlatformPublicationResult(
                    platform="instagram",
                    status="skipped",
                    error=f"Plateforme non supportee : {plat}",
                )
            )
            continue

        # Si une date future est demandee sans execution Celery immediate, marquer 'scheduled'
        if scheduled_at and scheduled_at > now_iso and not state.get("execute_now"):
            results.append(
                PlatformPublicationResult(
                    platform=platform,
                    status="scheduled",
                    published_at=scheduled_at,
                )
            )
            continue

        acct = accounts.get(platform) or {}
        ext_id = acct.get("external_id") or f"sandbox_{platform}_account"
        token = acct.get("access_token") or ""

        try:
            if platform == "instagram":
                res = publish_to_instagram(
                    ig_user_id=ext_id,
                    access_token=token,
                    caption=message,
                    image_url=image_url,
                    video_url=video_url,
                    media_type=media_type,
                )
            else:
                res = publish_to_facebook(
                    page_id=ext_id,
                    access_token=token,
                    message=message,
                    image_url=image_url,
                    video_url=video_url,
                    media_type=media_type,
                )
            results.append(
                PlatformPublicationResult(
                    platform=platform,
                    status="published",
                    external_post_id=res["id"],
                    published_at=res["published_at"],
                )
            )
        except Exception as exc:
            # Instagram et Facebook sont suivis separement : un echec n'annule pas l'autre
            results.append(
                PlatformPublicationResult(
                    platform=platform,
                    status="failed",
                    error=str(exc),
                )
            )

    out = PublicationResults(
        post_id=str(state.get("post_id") or ""),
        approved_version=int(approved_version),
        results=results,
    )
    return {"publication_results": out.model_dump()}
