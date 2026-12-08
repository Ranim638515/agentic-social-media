"""Routes de validation humaine (Human-in-the-Loop) : Approve, Edit, Request Revision, Reject."""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import Approval, Notification, Post, PostMedia, User
from app.orchestrator import resume_workflow
from app.routers.posts import PostEditIn, PostOut, serialize_post

router = APIRouter(prefix="/approvals", tags=["approvals"])


class DecisionIn(BaseModel):
    decision: Literal["approve", "edit", "revision", "reject"]
    comment: str = ""
    target: Literal["content", "visual", "both"] = "content"
    edited_draft: PostEditIn | None = None
    schedule: bool = False
    scheduled_at: datetime | None = None


class BulkApproveScheduleIn(BaseModel):
    comment: str = "Plan hebdomadaire valide et programme"
    schedules: dict[str, datetime] | None = None


@router.post("/posts/{post_id}/decide", response_model=PostOut)
def decide_on_post(
    post_id: uuid.UUID,
    body: DecisionIn,
    user: User = Depends(require_roles("admin", "approver", "editor")),
    db: Session = Depends(get_db),
):
    """Applique la decision humaine et met a jour le graphe LangGraph si en pause."""
    post = db.scalar(select(Post).where(Post.id == post_id, Post.tenant_id == user.tenant_id))
    if not post:
        raise HTTPException(404, "Publication introuvable")

    if body.decision == "approve":
        if body.scheduled_at is not None:
            post.scheduled_at = (
                body.scheduled_at.replace(tzinfo=timezone.utc)
                if body.scheduled_at.tzinfo is None
                else body.scheduled_at.astimezone(timezone.utc)
            )
        if body.schedule:
            if post.scheduled_at is None:
                raise HTTPException(
                    400,
                    "Veuillez definir une date de publication (scheduled_at) pour programmer ce post.",
                )
            post.status = "scheduled"
            notif_msg = (
                f"Post '{post.title[:50]}' approuve et programme pour le "
                f"{post.scheduled_at.strftime('%Y-%m-%d %H:%M UTC')}."
            )
        else:
            post.status = "approved"
            notif_msg = f"Post '{post.title[:60]}' approuve (v{post.version})."

        db.add(
            Approval(
                tenant_id=user.tenant_id,
                post_id=post.id,
                user_id=user.id,
                decision="approve",
                comment=body.comment,
                post_version=post.version,
            )
        )
        db.add(
            Notification(
                tenant_id=user.tenant_id,
                user_id=user.id,
                message=notif_msg,
            )
        )
        db.commit()
        db.refresh(post)
        return serialize_post(db, post)

    if body.decision == "edit":
        if body.edited_draft:
            for field in ("title", "caption", "cta", "hashtags", "scheduled_at"):
                val = getattr(body.edited_draft, field)
                if val is not None:
                    setattr(post, field, val)
        post.version += 1
        # Regle HITL : une version editee doit etre re-approuvee explicitement avant publication
        post.status = "in_review"
        db.add(
            Approval(
                tenant_id=user.tenant_id,
                post_id=post.id,
                user_id=user.id,
                decision="edit",
                comment=body.comment or "Contenu edite ; en attente d'approbation de la nouvelle version",
                post_version=post.version,
            )
        )
        db.commit()
        db.refresh(post)
        return serialize_post(db, post)

    if body.decision == "revision":
        post.status = "in_review"
        post.version += 1
        db.add(
            Approval(
                tenant_id=user.tenant_id,
                post_id=post.id,
                user_id=user.id,
                decision="revision",
                comment=body.comment,
                post_version=post.version,
            )
        )
        db.commit()

        # Tenter de reprendre le thread LangGraph si un checkpoint existe pour ce post/campagne
        thread_id = f"post:{post.id}"
        try:
            resumed = resume_workflow(
                thread_id=thread_id,
                resume_payload={
                    "decision": "revision",
                    "comment": body.comment or "Ameliorer la clarte et le CTA",
                    "target": body.target,
                },
            )
            st = resumed["state"]
            draft = st.get("post_draft") or {}
            if draft:
                post.title = draft.get("title", post.title)
                post.caption = draft.get("caption", post.caption)
                post.cta = draft.get("cta", post.cta)
                post.hashtags = draft.get("hashtags", post.hashtags)
            if st.get("quality_report"):
                post.quality_report = st["quality_report"]
            visual = st.get("visual_asset") or {}
            media_url = visual.get("video_url") or visual.get("image_url")
            media_kind = visual.get("media_type") or "image"
            if media_url:
                media = db.scalar(
                    select(PostMedia).where(PostMedia.post_id == post.id, PostMedia.tenant_id == user.tenant_id)
                )
                if media:
                    media.file_path = media_url
                    media.media_type = media_kind
                else:
                    db.add(
                        PostMedia(
                            tenant_id=user.tenant_id,
                            post_id=post.id,
                            file_path=media_url,
                            media_type=media_kind,
                        )
                    )
            db.commit()
        except Exception:
            # Si le post n'a pas de thread interrompu actif, la trace d'audit reste en base
            db.commit()

        db.refresh(post)
        return serialize_post(db, post)

    # reject
    post.status = "rejected"
    db.add(
        Approval(
            tenant_id=user.tenant_id,
            post_id=post.id,
            user_id=user.id,
            decision="reject",
            comment=body.comment,
            post_version=post.version,
        )
    )
    db.commit()
    db.refresh(post)
    return serialize_post(db, post)


@router.post("/campaigns/{campaign_id}/approve-schedule-all", response_model=list[PostOut])
def approve_and_schedule_campaign_posts(
    campaign_id: uuid.UUID,
    body: BulkApproveScheduleIn,
    user: User = Depends(require_roles("admin", "approver", "editor")),
    db: Session = Depends(get_db),
):
    """Approuve et programme ensemble tous les posts en attente d'une campagne."""
    posts = db.scalars(
        select(Post)
        .where(
            Post.campaign_id == campaign_id,
            Post.tenant_id == user.tenant_id,
            Post.status.in_(["in_review", "approved", "scheduled"]),
        )
        .order_by(Post.scheduled_at.asc(), Post.created_at.asc())
    ).all()
    if not posts:
        raise HTTPException(404, "Aucun post en attente ou programmable trouve pour cette campagne")

    schedules = body.schedules or {}
    now_utc = datetime.now(timezone.utc)
    for idx, post in enumerate(posts):
        custom_dt = schedules.get(str(post.id))
        if custom_dt is not None:
            post.scheduled_at = (
                custom_dt.replace(tzinfo=timezone.utc)
                if custom_dt.tzinfo is None
                else custom_dt.astimezone(timezone.utc)
            )
        elif post.scheduled_at is None:
            post.scheduled_at = now_utc + timedelta(hours=idx + 1)

        post.status = "scheduled"
        db.add(
            Approval(
                tenant_id=user.tenant_id,
                post_id=post.id,
                user_id=user.id,
                decision="approve",
                comment=body.comment,
                post_version=post.version,
            )
        )

    db.add(
        Notification(
            tenant_id=user.tenant_id,
            user_id=user.id,
            message=f"{len(posts)} publication(s) approuvee(s) et programmee(s) ensemble dans le calendrier.",
        )
    )
    db.commit()
    for p in posts:
        db.refresh(p)
    return [serialize_post(db, p) for p in posts]


@router.get("/posts/{post_id}")
def list_post_approvals(
    post_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = db.scalar(select(Post).where(Post.id == post_id, Post.tenant_id == user.tenant_id))
    if not post:
        raise HTTPException(404, "Publication introuvable")
    rows = db.scalars(
        select(Approval)
        .where(Approval.post_id == post_id, Approval.tenant_id == user.tenant_id)
        .order_by(Approval.created_at.desc())
    ).all()
    return [
        {
            "id": str(r.id),
            "decision": r.decision,
            "comment": r.comment,
            "post_version": r.post_version,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
