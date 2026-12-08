"""Routes multi-tenant pour la gestion et l'edition des posts (avec invalidation d'approbation)."""
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import Approval, Post, PostMedia, Publication, User

router = APIRouter(prefix="/posts", tags=["posts"])


class PostEditIn(BaseModel):
    title: str | None = None
    caption: str | None = None
    cta: str | None = None
    hashtags: list[str] | None = None
    scheduled_at: datetime | None = None


class MediaOut(BaseModel):
    id: uuid.UUID
    file_path: str
    media_type: str
    model_config = {"from_attributes": True}


class PublicationOut(BaseModel):
    id: uuid.UUID
    platform: str
    external_post_id: str
    status: str
    error: str
    published_at: datetime | None
    model_config = {"from_attributes": True}


class ApprovalOut(BaseModel):
    id: uuid.UUID
    decision: str
    comment: str
    post_version: int
    created_at: datetime
    model_config = {"from_attributes": True}


class PostOut(BaseModel):
    id: uuid.UUID
    campaign_id: uuid.UUID
    platform: str
    format: str
    title: str
    caption: str
    cta: str
    hashtags: list
    quality_report: dict
    status: str
    version: int
    scheduled_at: datetime | None
    created_at: datetime
    updated_at: datetime
    media: list[MediaOut] = []
    approvals: list[ApprovalOut] = []
    publications: list[PublicationOut] = []


def serialize_post(db: Session, post: Post) -> PostOut:
    media = db.scalars(
        select(PostMedia).where(PostMedia.post_id == post.id, PostMedia.tenant_id == post.tenant_id)
    ).all()
    approvals = db.scalars(
        select(Approval)
        .where(Approval.post_id == post.id, Approval.tenant_id == post.tenant_id)
        .order_by(Approval.created_at.desc())
    ).all()
    publications = db.scalars(
        select(Publication).where(Publication.post_id == post.id, Publication.tenant_id == post.tenant_id)
    ).all()
    return PostOut(
        id=post.id,
        campaign_id=post.campaign_id,
        platform=post.platform,
        format=post.format,
        title=post.title,
        caption=post.caption,
        cta=post.cta,
        hashtags=post.hashtags or [],
        quality_report=post.quality_report or {},
        status=post.status,
        version=post.version,
        scheduled_at=post.scheduled_at,
        created_at=post.created_at,
        updated_at=post.updated_at,
        media=[MediaOut.model_validate(m) for m in media],
        approvals=[ApprovalOut.model_validate(a) for a in approvals],
        publications=[PublicationOut.model_validate(p) for p in publications],
    )


@router.get("", response_model=list[PostOut])
def list_posts(
    campaign_id: uuid.UUID | None = Query(default=None),
    status: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Post).where(Post.tenant_id == user.tenant_id)
    if campaign_id:
        stmt = stmt.where(Post.campaign_id == campaign_id)
    if status:
        stmt = stmt.where(Post.status == status)
    posts = db.scalars(stmt.order_by(Post.created_at.desc())).all()
    return [serialize_post(db, p) for p in posts]


@router.get("/{post_id}", response_model=PostOut)
def get_post(
    post_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = db.scalar(select(Post).where(Post.id == post_id, Post.tenant_id == user.tenant_id))
    if not post:
        raise HTTPException(404, "Publication introuvable")
    return serialize_post(db, post)


@router.put("/{post_id}", response_model=PostOut)
def edit_post(
    post_id: uuid.UUID,
    data: PostEditIn,
    user: User = Depends(require_roles("admin", "editor", "approver")),
    db: Session = Depends(get_db),
):
    """Modifie un post. REGLE DE SECURITE : incremente `version` et invalide toute approbation."""
    post = db.scalar(select(Post).where(Post.id == post_id, Post.tenant_id == user.tenant_id))
    if not post:
        raise HTTPException(404, "Publication introuvable")

    content_changed = False
    for field in ("title", "caption", "cta", "hashtags"):
        val = getattr(data, field)
        if val is not None and val != getattr(post, field):
            setattr(post, field, val)
            content_changed = True

    schedule_changed = False
    if data.scheduled_at is not None:
        new_dt = (
            data.scheduled_at.replace(tzinfo=timezone.utc)
            if data.scheduled_at.tzinfo is None
            else data.scheduled_at.astimezone(timezone.utc)
        )
        cur_dt = (
            post.scheduled_at.replace(tzinfo=timezone.utc)
            if post.scheduled_at and post.scheduled_at.tzinfo is None
            else (post.scheduled_at.astimezone(timezone.utc) if post.scheduled_at else None)
        )
        if cur_dt != new_dt:
            post.scheduled_at = new_dt
            schedule_changed = True

    if content_changed:
        post.version += 1
        # Toute modification de contenu apres approbation invalide l'approbation precedente
        if post.status in {"approved", "scheduled", "rejected"}:
            post.status = "in_review"

    if content_changed or schedule_changed:
        db.commit()
        db.refresh(post)

    return serialize_post(db, post)


@router.post("/{post_id}/media", response_model=PostOut)
def upload_post_media(
    post_id: uuid.UUID,
    file: UploadFile = File(...),
    user: User = Depends(require_roles("admin", "editor", "approver")),
    db: Session = Depends(get_db),
):
    """Televerse une video MP4/MOV/WEBM ou une image locale sur un post (pret pour Facebook/Instagram)."""
    post = db.scalar(select(Post).where(Post.id == post_id, Post.tenant_id == user.tenant_id))
    if not post:
        raise HTTPException(404, "Publication introuvable")

    raw_name = (file.filename or "media").strip()
    ext = Path(raw_name).suffix.lower()
    video_exts = {".mp4", ".mov", ".m4v", ".webm"}
    image_exts = {".png", ".jpg", ".jpeg", ".webp"}
    if ext not in video_exts and ext not in image_exts:
        raise HTTPException(
            400,
            f"Format non supporte '{ext or raw_name}'. Extensions autorisees : MP4, MOV, WEBM, PNG, JPG, WEBP.",
        )

    media_kind = "video" if ext in video_exts else "image"
    tenant_dir = Path(settings.media_dir) / str(user.tenant_id)
    tenant_dir.mkdir(parents=True, exist_ok=True)
    out_name = f"upload_{uuid.uuid4().hex[:12]}{ext}"
    out_path = tenant_dir / out_name

    try:
        with out_path.open("wb") as dest:
            shutil.copyfileobj(file.file, dest)
    finally:
        file.file.close()

    public_path = f"/media/{user.tenant_id}/{out_name}"
    media_row = db.scalar(
        select(PostMedia).where(PostMedia.post_id == post.id, PostMedia.tenant_id == user.tenant_id)
    )
    if media_row:
        media_row.file_path = public_path
        media_row.media_type = media_kind
    else:
        db.add(
            PostMedia(
                tenant_id=user.tenant_id,
                post_id=post.id,
                file_path=public_path,
                media_type=media_kind,
            )
        )

    post.format = "video" if media_kind == "video" else (post.format if post.format in {"image", "carrousel"} else "image")
    if post.status in {"approved", "scheduled", "rejected"}:
        post.version += 1
        post.status = "in_review"

    db.commit()
    db.refresh(post)
    return serialize_post(db, post)
