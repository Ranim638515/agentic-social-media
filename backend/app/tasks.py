"""Taches asynchrones Celery : publication planifiee (Agent 8) et collecte KPIs (Agents 9 & 10)."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import select

from app.agents.analytics import analytics
from app.agents.learning import learning
from app.agents.publishing import publishing
from app.celery_app import celery_app
from app.database import SessionLocal
from app.models import Analytics, Approval, BrandMemory, Post, PostMedia, Publication, SocialAccount
from app.security import decrypt_token


@celery_app.task(name="app.tasks.publish_approved_post_task")
def publish_approved_post_task(post_id: str, tenant_id: str) -> dict:
    """Publie un post en verifiant en base que son approbation correspond a la version courante."""
    db = SessionLocal()
    try:
        pid = uuid.UUID(post_id)
        tid = uuid.UUID(tenant_id)
        post = db.scalar(select(Post).where(Post.id == pid, Post.tenant_id == tid))
        if not post:
            return {"status": "error", "error": "Post introuvable"}

        if post.status not in {"approved", "scheduled"}:
            return {"status": "rejected", "error": f"Statut invalide : {post.status}"}

        latest_approval = db.scalar(
            select(Approval)
            .where(Approval.post_id == post.id, Approval.tenant_id == tid)
            .order_by(Approval.created_at.desc())
        )
        if (
            not latest_approval
            or latest_approval.decision not in {"approve", "edit"}
            or latest_approval.post_version != post.version
        ):
            return {
                "status": "rejected",
                "error": "Approbation absente ou invalidee suite a une modification du post",
            }

        media = db.scalar(
            select(PostMedia).where(PostMedia.post_id == post.id, PostMedia.tenant_id == tid)
        )
        accounts_rows = db.scalars(
            select(SocialAccount).where(SocialAccount.tenant_id == tid)
        ).all()
        accounts = {
            row.platform: {
                "external_id": row.external_id,
                "access_token": decrypt_token(row.encrypted_token) if row.encrypted_token else "",
            }
            for row in accounts_rows
        }

        state = {
            "tenant_id": str(tid),
            "post_id": str(post.id),
            "campaign_id": str(post.campaign_id),
            "approval_status": "approved",
            "approved_version": post.version,
            "target_platforms": [post.platform],
            "execute_now": True,
            "post_draft": {
                "platform": post.platform,
                "format": post.format,
                "title": post.title,
                "caption": post.caption,
                "cta": post.cta,
                "hashtags": post.hashtags,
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
        }
        pub_out = publishing(state)
        results = pub_out["publication_results"]["results"]

        any_published = False
        for item in results:
            pub = Publication(
                tenant_id=tid,
                post_id=post.id,
                platform=item["platform"],
                external_post_id=item.get("external_post_id", ""),
                status=item["status"],
                error=item.get("error", ""),
                published_at=datetime.now(timezone.utc) if item["status"] == "published" else None,
            )
            db.add(pub)
            if item["status"] == "published":
                any_published = True

        if any_published:
            post.status = "published"
        db.commit()
        return pub_out
    finally:
        db.close()


@celery_app.task(name="app.tasks.collect_analytics_periodic_task")
def collect_analytics_periodic_task() -> dict:
    """Recupere periodiquement les metriques des publications publiees et met a jour BrandMemory."""
    db = SessionLocal()
    try:
        pubs = db.scalars(select(Publication).where(Publication.status == "published")).all()
        processed = 0
        for pub in pubs:
            account = db.scalar(
                select(SocialAccount).where(
                    SocialAccount.tenant_id == pub.tenant_id,
                    SocialAccount.platform == pub.platform,
                )
            )
            accounts = {}
            if account:
                accounts[pub.platform] = {
                    "external_id": account.external_id,
                    "access_token": decrypt_token(account.encrypted_token) if account.encrypted_token else "",
                }

            state = {
                "tenant_id": str(pub.tenant_id),
                "post_id": str(pub.post_id),
                "publication_results": {
                    "results": [
                        {
                            "platform": pub.platform,
                            "status": "published",
                            "external_post_id": pub.external_post_id,
                        }
                    ]
                },
                "social_accounts": accounts,
            }
            a_out = analytics(state)
            state.update(a_out)
            l_out = learning(state)

            db.add(
                Analytics(
                    tenant_id=pub.tenant_id,
                    publication_id=pub.id,
                    metrics=a_out["analytics_report"],
                )
            )
            mem_entry = l_out["brand_memory"][-1]
            db.add(
                BrandMemory(
                    tenant_id=pub.tenant_id,
                    content=mem_entry["content"],
                    embedding=mem_entry["embedding"],
                    extra=l_out["recommendations"],
                )
            )
            processed += 1
        db.commit()
        return {"processed": processed}
    finally:
        db.close()
