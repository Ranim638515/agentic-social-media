"""Routes multi-tenant pour les comptes sociaux connectes (tokens chiffres en base)."""
import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import SocialAccount, User
from app.security import decrypt_token, encrypt_token
from app.tools.meta_api import (
    _clean_meta_token,
    check_user_token_permissions,
    discover_facebook_pages,
    verify_meta_account,
)

router = APIRouter(prefix="/social-accounts", tags=["social-accounts"])


class SocialAccountIn(BaseModel):
    platform: Literal["instagram", "facebook"]
    account_name: str = Field(min_length=1, max_length=200)
    external_id: str = Field(min_length=1, max_length=100)
    access_token: str = Field(default="")


class MetaTokenDiscoverIn(BaseModel):
    access_token: str = Field(min_length=10)


class MetaTokenConnectIn(BaseModel):
    access_token: str = Field(min_length=10)
    page_id: str = ""
    connect_instagram: bool = True


class SocialAccountOut(BaseModel):
    """Ne retourne JAMAIS le token (ni en clair ni chiffre) au frontend."""
    id: uuid.UUID
    platform: str
    account_name: str
    external_id: str
    has_token: bool
    created_at: datetime


def _upsert_account(
    db: Session,
    *,
    tenant_id: uuid.UUID,
    platform: str,
    external_id: str,
    account_name: str,
    access_token: str,
) -> SocialAccount:
    cleaned_tok = _clean_meta_token(access_token)
    encrypted = encrypt_token(cleaned_tok) if cleaned_tok else ""
    existing = db.scalar(
        select(SocialAccount).where(
            SocialAccount.tenant_id == tenant_id,
            SocialAccount.platform == platform,
            SocialAccount.external_id == external_id,
        )
    )
    if existing:
        existing.account_name = account_name
        if encrypted:
            existing.encrypted_token = encrypted
        db.flush()
        return existing

    account = SocialAccount(
        tenant_id=tenant_id,
        platform=platform,
        account_name=account_name,
        external_id=external_id,
        encrypted_token=encrypted,
    )
    db.add(account)
    db.flush()
    return account


def _to_out(row: SocialAccount) -> SocialAccountOut:
    return SocialAccountOut(
        id=row.id,
        platform=row.platform,
        account_name=row.account_name,
        external_id=row.external_id,
        has_token=bool(row.encrypted_token),
        created_at=row.created_at,
    )


@router.get("", response_model=list[SocialAccountOut])
def list_social_accounts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(SocialAccount)
        .where(SocialAccount.tenant_id == user.tenant_id)
        .order_by(SocialAccount.created_at.desc())
    ).all()
    return [_to_out(r) for r in rows]


@router.post("", response_model=SocialAccountOut, status_code=201)
def connect_social_account(
    data: SocialAccountIn,
    user: User = Depends(require_roles("admin", "editor")),
    db: Session = Depends(get_db),
):
    account = _upsert_account(
        db,
        tenant_id=user.tenant_id,
        platform=data.platform,
        external_id=data.external_id,
        account_name=data.account_name,
        access_token=data.access_token,
    )
    db.commit()
    db.refresh(account)
    return _to_out(account)


@router.post("/discover-pages")
def discover_pages(
    body: MetaTokenDiscoverIn,
    user: User = Depends(require_roles("admin", "editor")),
):
    """Detecte les Pages Facebook (et Instagram Business lies) accessibles via un token Meta."""
    try:
        pages = discover_facebook_pages(body.access_token)
    except Exception as exc:
        raise HTTPException(400, f"Impossible de lire vos Pages Facebook : {exc}")
    granted = check_user_token_permissions(body.access_token)
    has_publish_perm = ("pages_manage_posts" in granted) if granted else True
    has_video_perm = ("publish_video" in granted) if granted else False
    return [
        {
            "page_id": p["id"],
            "name": p["name"],
            "category": p.get("category", ""),
            "instagram_business_id": p.get("instagram_business_id", ""),
            "instagram_username": p.get("instagram_username", ""),
            "has_pages_manage_posts": has_publish_perm,
            "has_publish_video": has_video_perm,
        }
        for p in pages
    ]


@router.post("/connect-by-token", response_model=list[SocialAccountOut], status_code=201)
def connect_facebook_page_by_token(
    body: MetaTokenConnectIn,
    user: User = Depends(require_roles("admin", "editor")),
    db: Session = Depends(get_db),
):
    """Recupere le Page Access Token officiel depuis Meta et connecte la Page Facebook (+ IG associe)."""
    try:
        pages = discover_facebook_pages(body.access_token)
    except Exception as exc:
        raise HTTPException(400, f"Erreur Meta Graph API : {exc}")

    selected = None
    if body.page_id.strip():
        for p in pages:
            if p["id"] == body.page_id.strip():
                selected = p
                break
        if selected is None:
            raise HTTPException(404, f"Page Facebook '{body.page_id}' introuvable avec ce token.")
    else:
        selected = pages[0]

    saved: list[SocialAccount] = []
    fb_row = _upsert_account(
        db,
        tenant_id=user.tenant_id,
        platform="facebook",
        external_id=selected["id"],
        account_name=selected["name"],
        access_token=selected["page_access_token"],
    )
    saved.append(fb_row)

    if body.connect_instagram and selected.get("instagram_business_id"):
        ig_name = (
            f"@{selected['instagram_username']}"
            if selected.get("instagram_username")
            else f"{selected['name']} (IG)"
        )
        ig_row = _upsert_account(
            db,
            tenant_id=user.tenant_id,
            platform="instagram",
            external_id=selected["instagram_business_id"],
            account_name=ig_name,
            access_token=selected["page_access_token"],
        )
        saved.append(ig_row)

    db.commit()
    for row in saved:
        db.refresh(row)
    return [_to_out(row) for row in saved]


@router.post("/{account_id}/verify")
def verify_connected_account(
    account_id: uuid.UUID,
    user: User = Depends(require_roles("admin", "editor", "approver")),
    db: Session = Depends(get_db),
):
    """Teste en direct la connexion vers Meta Graph API avec le token stocke chiffre."""
    account = db.scalar(
        select(SocialAccount).where(
            SocialAccount.id == account_id,
            SocialAccount.tenant_id == user.tenant_id,
        )
    )
    if not account:
        raise HTTPException(404, "Compte social introuvable")
    token = decrypt_token(account.encrypted_token) if account.encrypted_token else ""
    try:
        return verify_meta_account(
            platform=account.platform,
            external_id=account.external_id,
            access_token=token,
        )
    except Exception as exc:
        raise HTTPException(400, str(exc))


@router.delete("/{account_id}", status_code=204)
def disconnect_social_account(
    account_id: uuid.UUID,
    user: User = Depends(require_roles("admin", "editor")),
    db: Session = Depends(get_db),
):
    account = db.scalar(
        select(SocialAccount).where(
            SocialAccount.id == account_id,
            SocialAccount.tenant_id == user.tenant_id,
        )
    )
    if not account:
        raise HTTPException(404, "Compte social introuvable")
    db.delete(account)
    db.commit()
