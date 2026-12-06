"""Routes d'orchestration LangGraph : lancement campagne, publication securisee et analytics."""
import json
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import llm_client
from app.agents.analytics import analytics
from app.agents.learning import learning
from app.agents.publishing import publishing
from app.config import settings
from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import (
    AgentRun,
    Analytics,
    Approval,
    BrandMemory,
    BrandProfile,
    Campaign,
    ContentPlan,
    Notification,
    Post,
    PostMedia,
    Publication,
    SocialAccount,
    User,
)
from app.checkpointer import SQLAlchemyCheckpointer
from app.orchestrator import start_workflow
from app.routers.posts import PostOut, serialize_post
from app.security import decrypt_token
from app.tools.embeddings import compute_text_embedding, cosine_similarity

router = APIRouter(prefix="/workflows", tags=["workflows"])


class RunCampaignIn(BaseModel):
    business_description: str = ""
    platform: str = "instagram"
    posts_per_week: int = 3
    weeks: int = 1
    demo_mode: bool = False


class PublishPostIn(BaseModel):
    target_platforms: list[str] | None = None
    schedule_async: bool = False
    execute_now: bool = True


@contextmanager
def _demo_llm_context(campaign_goal: str, business_description: str, platform: str):
    """Simulateur LLM deterministe pour executer le graphe complet sans cle API externe."""
    goal = campaign_goal or "Developper la notoriete et l'engagement"
    desc = business_description or "Marque moderne eco-responsable"

    def fake_complete(system: str, user: str) -> str:
        s_low = system.lower()
        if "'business understanding'" in s_low:
            return json.dumps({
                "brand_name": "Atelier Naturel",
                "sector": "Cosmetiques & Bien-etre",
                "products_or_services": ["Serum Eclat Bio", "Creme Hydratante Naturelle"],
                "value_proposition": f"Solutions authentiques alignees sur : {desc[:80]}",
                "audience": "Jeunes actifs 24-42 ans sensibles a la qualite et la transparence",
                "tone": "Chaleureux, pedagogique et authentique",
                "languages": ["fr"],
                "visual_identity": {"colors": ["#2D6A4F", "#D8F3DC"], "style": "Minimaliste lumineux"},
                "forbidden_claims": ["guerison garantie", "miracle instantane"],
            })
        if "'research'" in s_low:
            return json.dumps({
                "sector_trends": [
                    {
                        "title": "Transparence des ingredients (Clean Beauty)",
                        "description": "Les audiences privilegient les routines simples et sourcees.",
                        "why_relevant": f"Directement lie a l'objectif : {goal}",
                        "source_url": "",
                    }
                ],
                "audience_insights": ["Forte demande de contenus educatifs courts", "Engagement eleve sur les carrousels"],
                "content_angles": [
                    {
                        "pillar": "Education",
                        "idea": "Decrypter les actifs naturels essentiels",
                        "format": "carrousel" if platform == "instagram" else "image",
                        "hook": "Savez-vous vraiment ce qui nourrit votre peau ?",
                        "platforms": ["instagram", "facebook"],
                    }
                ],
                "seasonal_or_timely_hooks": ["Routine de saison"],
                "trending_keywords_and_topics": ["soins naturels", "clean beauty", "routine eclat"],
                "competitor_opportunities": ["Montrer les coulisses de fabrication"],
                "sources": [],
            })
        if "'strategy'" in s_low:
            return json.dumps({
                "campaign_summary": f"Plan editorial axe sur : {goal}",
                "editorial_pillars": ["Education", "Coulisses", "Promotion"],
                "posting_cadence": "3 publications par semaine",
                "start_date": datetime.now(timezone.utc).date().isoformat(),
                "posts_per_week": 3,
                "weeks": 1,
                "items": [
                    {
                        "slot_index": 1,
                        "scheduled_date": datetime.now(timezone.utc).date().isoformat(),
                        "recommended_time": "18:00",
                        "platform": platform if platform in {"instagram", "facebook"} else "instagram",
                        "format": "carrousel" if platform == "instagram" else "image",
                        "pillar": "Education",
                        "topic": f"Lancement & valeur ajoutee : {goal[:60]}",
                        "objective": "engagement",
                        "angle": "Approche pedagogique et transparente",
                        "key_message": "Des formules pures, efficaces et respectueuses.",
                        "cta_direction": "Enregistrez ce post et decouvrez le lien en bio.",
                        "visual_brief": "Composition lumineuse avec accents vert foret et creme.",
                    }
                ],
            })
        if "'content generation'" in s_low:
            return json.dumps({
                "platform": platform if platform in {"instagram", "facebook"} else "instagram",
                "format": "carrousel" if platform == "instagram" else "image",
                "title": f"Votre routine eclat : {goal[:45]}",
                "hook": "Et si 3 gestes simples suffisaient a transformer votre quotidien ?",
                "caption": (
                    f"Decouvrez comment notre approche repond a votre objectif ({goal}). "
                    "Formule epuree, transparence totale et efficacite douce au service de votre peau."
                ),
                "cta": "Enregistrez ce post et partagez votre avis en commentaire !",
                "hashtags": ["#SoinsNaturels", "#CleanBeauty", "#RoutineEclat"],
                "keywords": ["soins naturels", "routine eclat"],
                "visual_prompt_hint": "Flacon minimaliste entoure de feuilles vertes sur fond lin clair",
                "language": "fr",
                "seo_notes": [],
            })
        if "'seo optimization'" in s_low:
            return json.dumps({
                "platform": platform if platform in {"instagram", "facebook"} else "instagram",
                "format": "carrousel" if platform == "instagram" else "image",
                "title": f"Routine Eclat Naturelle : {goal[:45]}",
                "hook": "Et si 3 gestes simples suffisaient a transformer votre quotidien ?",
                "caption": (
                    f"Decouvrez comment notre approche soins naturels repond a votre objectif ({goal}). "
                    "Formule clean beauty, transparence totale et efficacite douce."
                ),
                "cta": "Enregistrez ce post et cliquez sur le lien en bio pour en savoir plus !",
                "hashtags": ["#SoinsNaturels", "#CleanBeauty", "#RoutineEclat", "#BeauteResponsable"],
                "keywords": ["soins naturels", "clean beauty", "routine eclat"],
                "visual_prompt_hint": "Flacon minimaliste entoure de feuilles vertes sur fond lin clair",
                "language": "fr",
                "seo_notes": ["Mots-cles clean beauty integres", "CTA adapte a la plateforme"],
            })
        if "'quality control'" in s_low:
            return json.dumps({
                "score": 92,
                "brand_alignment": 94,
                "factual_accuracy": True,
                "meta_compliance": True,
                "visual_coherence": 90,
                "issues": [],
                "revision_instructions": "",
                "revision_target": "none",
                "decision": "accept",
            })
        return json.dumps({
            "top_performing_formats": ["carrousel"],
            "top_performing_pillars": ["Education"],
            "recommendations": [
                {
                    "category": "format_performance",
                    "insight": "Les contenus educatifs generent un taux d'enregistrement eleve.",
                    "recommendation": "Maintenir au moins 50% de publications educatives sur la prochaine campagne.",
                    "confidence": 0.88,
                    "applicable_platforms": ["instagram", "facebook"],
                }
            ],
            "memory_summary": "Format carrousel educatif tres performant pour l'engagement organique.",
        })

    with patch.object(llm_client, "complete", side_effect=fake_complete):
        yield


def _load_relevant_memories(db: Session, tenant_id: uuid.UUID, query_text: str, top_k: int = 5) -> list[dict]:
    """Recupere les souvenirs les plus pertinents par similarite vectorielle."""
    rows = db.scalars(
        select(BrandMemory)
        .where(BrandMemory.tenant_id == tenant_id)
        .order_by(BrandMemory.created_at.desc())
        .limit(50)
    ).all()
    if not rows:
        return []

    q_vec = compute_text_embedding(query_text)
    scored = []
    for r in rows:
        sim = cosine_similarity(q_vec, r.embedding or []) if r.embedding else 0.0
        scored.append((sim, r))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {"content": r.content, "recommendations": r.extra, "similarity": round(sim, 3)}
        for sim, r in scored[:top_k]
    ]


@router.post("/campaigns/{campaign_id}/run")
def run_campaign_workflow(
    campaign_id: uuid.UUID,
    body: RunCampaignIn,
    user: User = Depends(require_roles("admin", "editor")),
    db: Session = Depends(get_db),
):
    """Lance l'orchestrateur LangGraph jusqu'a l'interruption Human-in-the-Loop."""
    campaign = db.scalar(
        select(Campaign).where(Campaign.id == campaign_id, Campaign.tenant_id == user.tenant_id)
    )
    if not campaign:
        raise HTTPException(404, "Campagne introuvable")

    profile_row = db.scalar(
        select(BrandProfile).where(BrandProfile.tenant_id == user.tenant_id)
    )
    memories = _load_relevant_memories(db, user.tenant_id, campaign.goal or campaign.name)

    post_id = uuid.uuid4()
    thread_id = f"post:{post_id}"

    initial_state = {
        "tenant_id": str(user.tenant_id),
        "campaign_id": str(campaign.id),
        "post_id": str(post_id),
        "campaign_goal": campaign.goal or campaign.name,
        "business_description": body.business_description
        or (profile_row.data.get("value_proposition") if profile_row and profile_row.data else "")
        or campaign.goal
        or campaign.name,
        "posts_per_week": body.posts_per_week,
        "weeks": body.weeks,
        "brand_memory": memories,
        "target_platforms": [body.platform],
    }
    if profile_row and profile_row.data:
        initial_state["brand_profile"] = profile_row.data

    use_demo = body.demo_mode or (
        not settings.llm_api_key and settings.llm_provider.lower() != "ollama"
    )

    if use_demo:
        with _demo_llm_context(campaign.goal or campaign.name, initial_state["business_description"], body.platform):
            res = start_workflow(thread_id=thread_id, initial_state=initial_state)
    else:
        res = start_workflow(thread_id=thread_id, initial_state=initial_state)

    st = res["state"]
    if not profile_row and st.get("brand_profile"):
        bp = st["brand_profile"]
        db.add(
            BrandProfile(
                tenant_id=user.tenant_id,
                sector=bp.get("sector", ""),
                audience=bp.get("audience", ""),
                tone=bp.get("tone", ""),
                languages=bp.get("languages", []),
                visual_identity=bp.get("visual_identity", {}),
                data=bp,
            )
        )

    if st.get("content_plan"):
        db.add(
            ContentPlan(
                tenant_id=user.tenant_id,
                campaign_id=campaign.id,
                plan=st["content_plan"],
            )
        )

    draft = st.get("post_draft") or {}
    visual = st.get("visual_asset") or {}
    q_report = st.get("quality_report") or {}

    post = Post(
        id=post_id,
        tenant_id=user.tenant_id,
        campaign_id=campaign.id,
        platform=draft.get("platform") or body.platform,
        format=draft.get("format") or "image",
        title=draft.get("title") or campaign.name,
        caption=draft.get("caption") or "",
        cta=draft.get("cta") or "",
        hashtags=draft.get("hashtags") or [],
        quality_report=q_report,
        status="in_review",
        version=1,
    )
    db.add(post)
    db.flush()

    if visual.get("image_url"):
        db.add(
            PostMedia(
                tenant_id=user.tenant_id,
                post_id=post.id,
                file_path=visual["image_url"],
                media_type="image",
            )
        )

    campaign.status = "in_review"
    db.add(
        Notification(
            tenant_id=user.tenant_id,
            user_id=user.id,
            message=f"Nouveau post pret pour validation humaine : '{post.title[:60]}'.",
        )
    )
    db.commit()
    db.refresh(post)

    return {
        "thread_id": thread_id,
        "interrupted": res["interrupted"],
        "next_nodes": res["next_nodes"],
        "demo_mode": use_demo,
        "content_plan": st.get("content_plan") or {},
        "visual_asset": visual,
        "post": serialize_post(db, post),
    }


@router.post("/posts/{post_id}/publish")
def publish_approved_post(
    post_id: uuid.UUID,
    body: PublishPostIn,
    user: User = Depends(require_roles("admin", "approver", "editor")),
    db: Session = Depends(get_db),
):
    """Publie un post en verifiant strictement que l'approbation correspond a la version courante."""
    post = db.scalar(select(Post).where(Post.id == post_id, Post.tenant_id == user.tenant_id))
    if not post:
        raise HTTPException(404, "Publication introuvable")

    if post.status not in {"approved", "scheduled"}:
        raise HTTPException(
            400,
            f"Publication bloquee : statut='{post.status}'. Une approbation humaine est obligatoire.",
        )

    latest_approval = db.scalar(
        select(Approval)
        .where(Approval.post_id == post.id, Approval.tenant_id == user.tenant_id)
        .order_by(Approval.created_at.desc())
    )
    if (
        not latest_approval
        or latest_approval.decision != "approve"
        or latest_approval.post_version != post.version
    ):
        raise HTTPException(
            400,
            "Approbation absente ou invalidee suite a une modification du post. Re-approbation requise.",
        )

    if body.schedule_async:
        from app.tasks import publish_approved_post_task

        task = publish_approved_post_task.delay(str(post.id), str(user.tenant_id))
        post.status = "scheduled"
        db.commit()
        return {"mode": "celery", "task_id": task.id, "post": serialize_post(db, post)}

    media = db.scalar(
        select(PostMedia).where(PostMedia.post_id == post.id, PostMedia.tenant_id == user.tenant_id)
    )
    accounts_rows = db.scalars(
        select(SocialAccount).where(SocialAccount.tenant_id == user.tenant_id)
    ).all()
    accounts = {
        row.platform: {
            "external_id": row.external_id,
            "access_token": decrypt_token(row.encrypted_token) if row.encrypted_token else "",
        }
        for row in accounts_rows
    }

    target_platforms = body.target_platforms or [post.platform]
    thread_id = f"post:{post.id}"
    use_demo = not settings.llm_api_key and settings.llm_provider.lower() != "ollama"

    def _run_downstream():
        state = {
            "tenant_id": str(user.tenant_id),
            "post_id": str(post.id),
            "campaign_id": str(post.campaign_id),
            "approval_status": "approved",
            "approved_version": post.version,
            "target_platforms": target_platforms,
            "execute_now": body.execute_now,
            "post_draft": {
                "platform": post.platform,
                "format": post.format,
                "title": post.title,
                "caption": post.caption,
                "cta": post.cta,
                "hashtags": post.hashtags or [],
            },
            "visual_asset": {"image_url": media.file_path if media else ""},
            "social_accounts": accounts,
            "current_item": {"format": post.format, "pillar": "Campagne"},
        }
        p = publishing(state)
        state.update(p)
        a = analytics(state)
        state.update(a)
        l = learning(state)
        return p, a, l

    if use_demo:
        with _demo_llm_context(post.title, post.caption, post.platform):
            pub_out, a_out, l_out = _run_downstream()
    else:
        pub_out, a_out, l_out = _run_downstream()

    # Nettoyer le checkpoint interrompu s'il existe apres publication reussie
    try:
        SQLAlchemyCheckpointer().delete_thread(thread_id)
    except Exception:
        pass

    any_published = False
    for item in pub_out["publication_results"]["results"]:
        pub = Publication(
            tenant_id=user.tenant_id,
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
                    tenant_id=user.tenant_id,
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
                    tenant_id=user.tenant_id,
                    content=mem_entry["content"],
                    embedding=mem_entry.get("embedding"),
                    extra=l_out.get("recommendations") or {},
                )
            )

    db.commit()
    db.refresh(post)
    return {
        "mode": "sync",
        "publication_results": pub_out["publication_results"],
        "analytics_report": a_out["analytics_report"],
        "recommendations": l_out["recommendations"],
        "post": serialize_post(db, post),
    }


@router.get("/campaigns/{campaign_id}/runs")
def list_campaign_runs(
    campaign_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(AgentRun)
        .where(AgentRun.tenant_id == user.tenant_id, AgentRun.campaign_id == campaign_id)
        .order_by(AgentRun.created_at.asc())
    ).all()
    return [
        {
            "id": str(r.id),
            "agent_name": r.agent_name,
            "status": r.status,
            "output": r.output,
            "error": r.error,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/analytics/summary")
def analytics_summary(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    pubs = db.scalars(
        select(Publication).where(Publication.tenant_id == user.tenant_id)
    ).all()
    analytics_rows = db.scalars(
        select(Analytics).where(Analytics.tenant_id == user.tenant_id).order_by(Analytics.fetched_at.desc())
    ).all()
    memories = db.scalars(
        select(BrandMemory).where(BrandMemory.tenant_id == user.tenant_id).order_by(BrandMemory.created_at.desc())
    ).all()

    total_reach = 0
    total_impressions = 0
    total_engagement = 0
    for row in analytics_rows:
        m = row.metrics or {}
        total_reach += int(m.get("total_reach") or 0)
        total_impressions += int(m.get("total_impressions") or 0)
        total_engagement += int(m.get("total_engagement") or 0)

    return {
        "total_publications": len(pubs),
        "published_count": sum(1 for p in pubs if p.status == "published"),
        "failed_count": sum(1 for p in pubs if p.status == "failed"),
        "total_reach": total_reach,
        "total_impressions": total_impressions,
        "total_engagement": total_engagement,
        "memories": [
            {
                "id": str(m.id),
                "content": m.content,
                "extra": m.extra,
                "created_at": m.created_at.isoformat(),
            }
            for m in memories[:10]
        ],
    }
