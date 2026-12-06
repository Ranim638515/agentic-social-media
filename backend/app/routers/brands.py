"""Routes multi-tenant pour le profil de marque et les produits (Agent 1)."""
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.business_understanding import business_understanding
from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import BrandProduct, BrandProfile, User

router = APIRouter(prefix="/brands", tags=["brands"])


class BrandProfileIn(BaseModel):
    brand_name: str = ""
    sector: str = ""
    audience: str = ""
    tone: str = ""
    languages: list[str] = Field(default_factory=lambda: ["fr"])
    visual_identity: dict = Field(default_factory=dict)
    products_or_services: list[str] = Field(default_factory=list)
    value_proposition: str = ""
    forbidden_claims: list[str] = Field(default_factory=list)


class AnalyzeBrandIn(BaseModel):
    business_description: str = Field(min_length=10)
    campaign_goal: str = ""


class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""


class ProductOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    model_config = {"from_attributes": True}


class BrandProfileOut(BaseModel):
    id: uuid.UUID
    sector: str
    audience: str
    tone: str
    languages: list
    visual_identity: dict
    data: dict
    products: list[ProductOut] = Field(default_factory=list)


def _get_or_create_profile(db: Session, tenant_id: uuid.UUID) -> BrandProfile | None:
    return db.scalar(select(BrandProfile).where(BrandProfile.tenant_id == tenant_id))


def _serialize_profile(db: Session, profile: BrandProfile) -> BrandProfileOut:
    products = db.scalars(
        select(BrandProduct).where(
            BrandProduct.tenant_id == profile.tenant_id,
            BrandProduct.brand_profile_id == profile.id,
        )
    ).all()
    return BrandProfileOut(
        id=profile.id,
        sector=profile.sector,
        audience=profile.audience,
        tone=profile.tone,
        languages=profile.languages,
        visual_identity=profile.visual_identity,
        data=profile.data,
        products=[ProductOut.model_validate(p) for p in products],
    )


@router.get("/profile", response_model=BrandProfileOut)
def get_brand_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = _get_or_create_profile(db, user.tenant_id)
    if not profile:
        raise HTTPException(404, "Profil de marque non configure")
    return _serialize_profile(db, profile)


@router.put("/profile", response_model=BrandProfileOut)
def upsert_brand_profile(
    data: BrandProfileIn,
    user: User = Depends(require_roles("admin", "editor")),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user.tenant_id)
    payload_dict = data.model_dump()
    if not profile:
        profile = BrandProfile(
            tenant_id=user.tenant_id,
            sector=data.sector,
            audience=data.audience,
            tone=data.tone,
            languages=data.languages,
            visual_identity=data.visual_identity,
            data=payload_dict,
        )
        db.add(profile)
    else:
        profile.sector = data.sector
        profile.audience = data.audience
        profile.tone = data.tone
        profile.languages = data.languages
        profile.visual_identity = data.visual_identity
        profile.data = payload_dict
    db.commit()
    db.refresh(profile)
    return _serialize_profile(db, profile)


@router.post("/profile/analyze", response_model=BrandProfileOut)
def analyze_brand_with_agent(
    body: AnalyzeBrandIn,
    user: User = Depends(require_roles("admin", "editor")),
    db: Session = Depends(get_db),
):
    """Execute l'Agent 1 (Business Understanding) et sauvegarde le profil en base."""
    res = business_understanding(
        {
            "tenant_id": str(user.tenant_id),
            "business_description": body.business_description,
            "campaign_goal": body.campaign_goal,
        }
    )
    bp = res["brand_profile"]
    profile = _get_or_create_profile(db, user.tenant_id)
    if not profile:
        profile = BrandProfile(tenant_id=user.tenant_id)
        db.add(profile)

    profile.sector = bp.get("sector", "")
    profile.audience = bp.get("audience", "")
    profile.tone = bp.get("tone", "")
    profile.languages = bp.get("languages", [])
    profile.visual_identity = bp.get("visual_identity", {})
    profile.data = bp
    db.flush()

    for prod_name in bp.get("products_or_services") or []:
        exists = db.scalar(
            select(BrandProduct).where(
                BrandProduct.tenant_id == user.tenant_id,
                BrandProduct.brand_profile_id == profile.id,
                BrandProduct.name == prod_name,
            )
        )
        if not exists:
            db.add(
                BrandProduct(
                    tenant_id=user.tenant_id,
                    brand_profile_id=profile.id,
                    name=prod_name[:200],
                    description="",
                )
            )

    db.commit()
    db.refresh(profile)
    return _serialize_profile(db, profile)


@router.post("/products", response_model=ProductOut, status_code=201)
def add_product(
    data: ProductIn,
    user: User = Depends(require_roles("admin", "editor")),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user.tenant_id)
    if not profile:
        profile = BrandProfile(tenant_id=user.tenant_id, data={})
        db.add(profile)
        db.flush()

    product = BrandProduct(
        tenant_id=user.tenant_id,
        brand_profile_id=profile.id,
        name=data.name,
        description=data.description,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.delete("/products/{product_id}", status_code=204)
def delete_product(
    product_id: uuid.UUID,
    user: User = Depends(require_roles("admin", "editor")),
    db: Session = Depends(get_db),
):
    product = db.scalar(
        select(BrandProduct).where(
            BrandProduct.id == product_id,
            BrandProduct.tenant_id == user.tenant_id,
        )
    )
    if not product:
        raise HTTPException(404, "Produit introuvable")
    db.delete(product)
    db.commit()
