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
from app.security import encrypt_token

router = APIRouter(prefix="/social-accounts", tags=["social-accounts"])


class SocialAccountIn(BaseModel):
    platform: Literal["instagram", "facebook"]
    account_name: str = Field(min_length=1, max_length=200)
    external_id: str = Field(min_length=1, max_length=100)
    access_token: str = Field(default="")


class SocialAccountOut(BaseModel):
    """Ne retourne JAMAIS le token (ni en clair ni chiffre) au frontend."""
    id: uuid.UUID
    platform: str
    account_name: str
    external_id: str
    has_token: bool
    created_at: datetime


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
    encrypted = encrypt_token(data.access_token) if data.access_token else ""
    existing = db.scalar(
        select(SocialAccount).where(
            SocialAccount.tenant_id == user.tenant_id,
            SocialAccount.platform == data.platform,
            SocialAccount.external_id == data.external_id,
        )
    )
    if existing:
        existing.account_name = data.account_name
        if encrypted:
            existing.encrypted_token = encrypted
        db.commit()
        db.refresh(existing)
        return _to_out(existing)

    account = SocialAccount(
        tenant_id=user.tenant_id,
        platform=data.platform,
        account_name=data.account_name,
        external_id=data.external_id,
        encrypted_token=encrypted,
    )
    db.add(account)
    db.commit()
    db.refresh(account)
    return _to_out(account)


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
