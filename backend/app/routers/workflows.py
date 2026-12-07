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
    post_format: str = "image"  # image | carrousel | reel | video | story
    image_provider: str = ""
    posts_per_week: int = 3
    weeks: int = 1
    demo_mode: bool = False


class PublishPostIn(BaseModel):
    target_platforms: list[str] | None = None
    schedule_async: bool = False
    execute_now: bool = True


def _word_cut(text: str, limit: int) -> str:
    clean = " ".join((text or "").strip().split())
    if len(clean) <= limit:
        return clean
    return clean[: limit + 1].rsplit(" ", 1)[0].rstrip(" ,;:-—–") or clean[:limit]


@contextmanager
def _demo_llm_context(
    campaign_goal: str,
    business_description: str,
    platform: str,
    post_format: str = "image",
    brand_name_hint: str = "",
):
    """Simulateur LLM contextuel adapte dynamiquement a l'entreprise et l'objectif fournis."""
    import re

    goal = (campaign_goal or "Developper la notoriete et l'engagement").strip()
    desc = (business_description or "Marque moderne et authentique").strip()
    fmt = post_format or ("carrousel" if platform == "instagram" else "image")

    hex_colors = re.findall(r"#[0-9A-Fa-f]{6}", desc) or ["#2D6A4F", "#D8F3DC"]
    split_match = re.split(r"\s+(?:est|fabrique|propose|vend|offre|cree|developpe)\b|[,.—–-]", desc, maxsplit=1, flags=re.IGNORECASE)
    first_words = (split_match[0] if split_match else "").strip()
    inferred_brand = (
        brand_name_hint.strip()
        if brand_name_hint and brand_name_hint.strip().lower() not in {"ma marque", "brand"}
        else (first_words[:32] if 2 <= len(first_words) <= 36 else "Atelier Naturel")
    )
    headline = _word_cut(goal, 40)
    scene_hint = f"{desc[:140]} — {goal[:90]}"

    def fake_complete(system: str, user: str) -> str:
        s_low = system.lower()
        if "'business understanding'" in s_low:
            return json.dumps({
                "brand_name": inferred_brand,
                "sector": "Commerce & Lifestyle",
                "products_or_services": [goal[:60]],
                "value_proposition": desc[:160],
                "audience": "Clients locaux et digitaux 20-45 ans",
                "tone": "Chaleureux, authentique et inspirant",
                "languages": ["fr"],
                "visual_identity": {"colors": hex_colors[:2], "style": "Editorial moderne lumineux"},
                "forbidden_claims": ["guerison garantie", "miracle instantane"],
            })
        if "'research'" in s_low:
            return json.dumps({
                "sector_trends": [
                    {
                        "title": f"Tendances actuelles autour de : {goal[:50]}",
                        "description": "Les contenus authentiques et immersifs generent 2x plus d'interactions.",
                        "why_relevant": f"Directement lie a l'objectif : {goal}",
                        "source_url": "",
                    }
                ],
                "audience_insights": ["Forte demande de visuels immersifs", "Engagement eleve sur les formats courts"],
                "content_angles": [
                    {
                        "pillar": "Decouverte",
                        "idea": goal[:80],
                        "format": fmt,
                        "hook": f"Decouvrez l'univers {inferred_brand} !",
                        "platforms": ["instagram", "facebook"],
                    }
                ],
                "seasonal_or_timely_hooks": ["Nouveaute de saison"],
                "trending_keywords_and_topics": [inferred_brand.lower(), "nouveaute", "qualite"],
                "competitor_opportunities": ["Mettre en avant le savoir-faire artisanal"],
                "sources": [],
            })
        if "'strategy'" in s_low:
            return json.dumps({
                "campaign_summary": f"Plan editorial axe sur : {goal}",
                "editorial_pillars": ["Decouverte", "Coulisses", "Offre"],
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
                        "format": fmt,
                        "pillar": "Decouverte",
                        "topic": goal[:70],
                        "objective": "engagement",
                        "angle": "Approche immersive et authentique",
                        "key_message": desc[:120],
                        "cta_direction": "Enregistrez ce post et decouvrez-en plus en bio.",
                        "visual_brief": scene_hint,
                    }
                ],
            })
        if "'content generation'" in s_low:
            return json.dumps({
                "platform": platform if platform in {"instagram", "facebook"} else "instagram",
                "format": fmt,
                "title": headline,
                "hook": f"Decouvrez l'essentiel signe {inferred_brand}",
                "caption": f"{desc[:160]}\n\nFocus campagne : {goal}.",
                "cta": "Decouvrir maintenant",
                "hashtags": [f"#{re.sub(r'[^a-zA-Z0-9]', '', inferred_brand) or 'Marque'}", "#Nouveaute", "#Tendance"],
                "keywords": [inferred_brand.lower(), "nouveaute"],
                "visual_prompt_hint": scene_hint,
                "language": "fr",
                "seo_notes": [],
            })
        if "'seo optimization'" in s_low:
            clean_tag = "#" + (re.sub(r"[^a-zA-Z0-9]", "", inferred_brand) or "Marque")
            return json.dumps({
                "platform": platform if platform in {"instagram", "facebook"} else "instagram",
                "format": fmt,
                "title": headline,
                "hook": f"L'alliance parfaite entre style et qualite {inferred_brand}",
                "caption": f"{desc[:160]}\n\nObjectif : {goal}.",
                "cta": "Enregistrer & decouvrir",
                "hashtags": [clean_tag, "#Nouveaute", "#Qualite", "#Inspiration"],
                "keywords": [inferred_brand.lower(), "nouveaute", "inspiration"],
                "visual_prompt_hint": scene_hint,
                "language": "fr",
                "seo_notes": ["Mots-cles adaptes a la marque", "CTA optimise pour la plateforme"],
            })
        if "creative director" in s_low or "visualpromptspec" in s_low:
            ctx_low = f"{desc} {goal}".lower()
            if any(w in ctx_low for w in ("serum", "cosmet", "bio", "peau", "beaute", "botani", "creme", "soin")):
                hero_p = "Editorial commercial product photography of a frosted green glass botanical skincare serum bottle resting on warm travertine stone beside fresh green eucalyptus leaves, golden hour window sunlight casting crisp shadows, shallow depth of field 50mm f/1.8, luxury skincare campaign, no cartoon, no anime, no text, no watermark"
                s1_p = hero_p
                s2_p = "Macro close-up editorial shot of golden botanical serum drops glistening on natural stone texture with warm morning sunlight and soft green foliage bokeh, luxury beauty photography, no text, no watermark"
            elif any(w in ctx_low for w in ("gym", "sport", "fitness", "muscul", "entrain", "coach")):
                hero_p = "Dramatic editorial fitness studio photography inside a sleek dark architectural gym, warm amber rim lighting over matte black dumbbells and athletic equipment, shallow depth of field 50mm f/1.8, cinematic magazine aesthetic, no cartoon, no anime, no text, no watermark"
                s1_p = hero_p
                s2_p = "Close-up athletic lifestyle shot of textured kettlebells and chalked hands in moody sunlit gym atmosphere, high-contrast commercial sports photography, no text, no watermark"
            else:
                hero_p = f"Luxury editorial commercial photography showcasing {inferred_brand}, refined natural materials, travertine and linen styling, warm golden hour studio lighting, shallow depth of field 50mm f/1.8, clean Vogue magazine composition, no cartoon, no anime, no text, no watermark"
                s1_p = hero_p
                s2_p = f"Close-up artisan studio product detail for {inferred_brand}, warm natural sunlight, tactile textures and soft bokeh background, commercial photography, no text, no watermark"
            return json.dumps({
                "image_prompt": hero_p,
                "video_scene_1_prompt": s1_p,
                "video_scene_2_prompt": s2_p,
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
        "image_provider": body.image_provider or settings.image_provider,
        "requested_format": body.post_format,
    }
    if profile_row and profile_row.data:
        initial_state["brand_profile"] = profile_row.data

    use_demo = body.demo_mode or (
        not settings.llm_api_key and settings.llm_provider.lower() != "ollama"
    )

    try:
        if use_demo:
            saved_brand = (
                (profile_row.data or {}).get("brand_name", "")
                if profile_row and profile_row.data
                else ""
            )
            with _demo_llm_context(
                campaign.goal or campaign.name,
                initial_state["business_description"],
                body.platform,
                body.post_format,
                brand_name_hint=saved_brand,
            ):
                res = start_workflow(thread_id=thread_id, initial_state=initial_state)
        else:
            res = start_workflow(thread_id=thread_id, initial_state=initial_state)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Erreur workflow IA : {exc}")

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

    media_url = visual.get("video_url") or visual.get("image_url")
    media_kind = visual.get("media_type") or "image"
    if media_url:
        db.add(
            PostMedia(
                tenant_id=user.tenant_id,
                post_id=post.id,
                file_path=media_url,
                media_type=media_kind,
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


@router.get("/config-status")
def config_status(user: User = Depends(get_current_user)):
    """Indique au frontend si un LLM reel (ex. Groq) et quel moteur visuel sont configures."""
    provider = settings.llm_provider.lower()
    llm_ok = bool(settings.llm_api_key) or provider == "ollama"
    return {
        "llm_configured": llm_ok,
        "llm_provider": provider if llm_ok else "demo",
        "image_provider": settings.image_provider,
    }
