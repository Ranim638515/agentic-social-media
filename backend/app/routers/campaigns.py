"""Exemple de ROUTE MULTI-TENANT : modele a copier pour les autres ressources."""
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import Campaign, User

router = APIRouter(prefix="/campaigns", tags=["campaigns"])


class CampaignIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    goal: str = ""


class CampaignOut(BaseModel):
    id: uuid.UUID
    name: str
    goal: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


@router.post("", response_model=CampaignOut, status_code=201)
def create_campaign(data: CampaignIn, user: User = Depends(require_roles("admin", "editor")),
                    db: Session = Depends(get_db)):
    campaign = Campaign(tenant_id=user.tenant_id, created_by=user.id, name=data.name, goal=data.goal)
    db.add(campaign)
    db.commit()
    db.refresh(campaign)
    return campaign


@router.get("", response_model=list[CampaignOut])
def list_campaigns(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Campaign).where(Campaign.tenant_id == user.tenant_id)
                      .order_by(Campaign.created_at.desc())).all()


@router.get("/{campaign_id}", response_model=CampaignOut)
def get_campaign(campaign_id: uuid.UUID, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    campaign = db.scalar(select(Campaign).where(Campaign.id == campaign_id,
                                                Campaign.tenant_id == user.tenant_id))
    if not campaign:  # 404 aussi pour une campagne d'un autre tenant : on ne revele rien
        raise HTTPException(404, "Campagne introuvable")
    return campaign
