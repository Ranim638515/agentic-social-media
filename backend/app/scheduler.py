"""Service de publication et planificateur automatique pour les posts programmes (scheduled_at)."""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.analytics import analytics
from app.agents.learning import learning
from app.agents.publishing import publishing
from app.checkpointer import SQLAlchemyCheckpointer
from app.config import settings
from app.database import SessionLocal
from app.models import (
    Analytics,
    Approval,
    BrandMemory,
    Notification,
    Post,
    PostMedia,
    Publication,
    SocialAccount,
)
from app.security import decrypt_token


def execute_post_publication(
    db: Session,
    post: Post,
    *,
    target_platforms: list[str] | None = None,
    execute_now: bool = True,
    demo_context_fn=None,
) -> dict:
    """Execute Agents 8 -> 10 (Publishing -> Analytics -> Learning) et persiste les resultats."""
    media = db.scalar(
        select(PostMedia).where(PostMedia.post_id == post.id, PostMedia.tenant_id == post.tenant_id)
    )
    accounts_rows = db.scalars(
        select(SocialAccount).where(SocialAccount.tenant_id == post.tenant_id)
    ).all()
    accounts = {
        row.platform: {
            "external_id": row.external_id,
            "access_token": decrypt_token(row.encrypted_token) if row.encrypted_token else "",
        }
        for row in accounts_rows
    }

    platforms = target_platforms or [post.platform]
    thread_id = f"post:{post.id}"
    use_demo = not settings.llm_api_key and settings.llm_provider.lower() != "ollama"

    def _run_downstream():
        state = {
            "tenant_id": str(post.tenant_id),
            "post_id": str(post.id),
            "campaign_id": str(post.campaign_id),
            "approval_status": "approved",
            "approved_version": post.version,
            "target_platforms": platforms,
            "execute_now": execute_now,
            "post_draft": {
                "platform": post.platform,
                "format": post.format,
                "title": post.title,
                "caption": post.caption,
                "cta": post.cta,
                "hashtags": post.hashtags or [],
            },
            "visual_asset": (
                {
                    "media_type": media.media_type,
                    "video_url": media.file_path if media.media_type == "video" else "",
                    "image_url": media.file_path if media.media_type != "video" else "",
                }
                if media
                else {}
            ),
            "social_accounts": accounts,
            "current_item": {"format": post.format, "pillar": "Campagne"},
        }
        p = publishing(state)
        state.update(p)
        a = analytics(state)
        state.update(a)
        l = learning(state)
        return p, a, l

    if use_demo and demo_context_fn is not None:
        with demo_context_fn(post.title, post.caption, post.platform):
            pub_out, a_out, l_out = _run_downstream()
    else:
        pub_out, a_out, l_out = _run_downstream()

    try:
        SQLAlchemyCheckpointer().delete_thread(thread_id)
    except Exception:
        pass

    any_published = False
    for item in pub_out["publication_results"]["results"]:
        pub = Publication(
            tenant_id=post.tenant_id,
            post_id=post.id,
            platform=item["platform"],
            external_post_id=item.get("external_post_id", ""),
            status=item["status"],
            error=item.get("error", ""),
            published_at=datetime.now(timezone.utc) if item["status"] == "published" else None,
        )
        db.add(pub)
        db.flush()

        if item["status"] == "published":
            any_published = True
            db.add(
                Analytics(
                    tenant_id=post.tenant_id,
                    publication_id=pub.id,
                    metrics=a_out["analytics_report"],
                )
            )

    if any_published:
        post.status = "published"
        mem_entry = (l_out.get("brand_memory") or [{}])[-1]
        if mem_entry.get("content"):
            db.add(
                BrandMemory(
                    tenant_id=post.tenant_id,
                    content=mem_entry["content"],
                    embedding=mem_entry.get("embedding"),
                    extra=l_out.get("recommendations") or {},
                )
            )

    db.commit()
    db.refresh(post)
    return {
        "publication_results": pub_out["publication_results"],
        "analytics_report": a_out["analytics_report"],
        "recommendations": l_out["recommendations"],
    }


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def publish_due_scheduled_posts(db: Session | None = None, tenant_id=None) -> list[dict]:
    """Publie automatiquement tous les posts approuves dont `scheduled_at <= maintenant`."""
    own_session = db is None
    session = db or SessionLocal()
    results: list[dict] = []
    try:
        stmt = select(Post).where(Post.status == "scheduled", Post.scheduled_at.is_not(None))
        if tenant_id is not None:
            stmt = stmt.where(Post.tenant_id == tenant_id)
        scheduled_posts = session.scalars(stmt).all()
        now_utc = datetime.now(timezone.utc)

        for post in scheduled_posts:
            if post.scheduled_at is None or _to_utc(post.scheduled_at) > now_utc:
                continue

            latest_approval = session.scalar(
                select(Approval)
                .where(Approval.post_id == post.id, Approval.tenant_id == post.tenant_id)
                .order_by(Approval.created_at.desc())
            )
            if (
                not latest_approval
                or latest_approval.decision != "approve"
                or latest_approval.post_version != post.version
            ):
                continue

            out = execute_post_publication(session, post, target_platforms=[post.platform], execute_now=True)
            pub_items = (out.get("publication_results") or {}).get("results") or []
            failed_msgs = [i.get("error") for i in pub_items if i.get("status") == "failed" and i.get("error")]
            if post.status == "published":
                session.add(
                    Notification(
                        tenant_id=post.tenant_id,
                        user_id=latest_approval.user_id,
                        message=f"Publication automatique reussie sur {post.platform} : '{post.title[:50]}'.",
                    )
                )
                results.append(
                    {
                        "post_id": str(post.id),
                        "platform": post.platform,
                        "title": post.title,
                        "status": post.status,
                        "publication_results": out["publication_results"],
                    }
                )
            else:
                session.add(
                    Notification(
                        tenant_id=post.tenant_id,
                        user_id=latest_approval.user_id,
                        message=f"Echec publication automatique {post.platform} : {'; '.join(failed_msgs)[:160]}",
                    )
                )
            session.commit()
    finally:
        if own_session:
            session.close()
    return results
