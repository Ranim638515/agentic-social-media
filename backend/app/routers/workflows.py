"""Routes d'orchestration LangGraph : lancement campagne (mono ou multi-posts), publication securisee, planificateur et analytics."""
import json
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timezone
from unittest.mock import patch

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import llm_client
from app.agents.strategy import _build_schedule_dates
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
    User,
)
from app.orchestrator import start_workflow
from app.routers.posts import serialize_post
from app.scheduler import execute_post_publication, publish_due_scheduled_posts
from app.tools.embeddings import compute_text_embedding, cosine_similarity

router = APIRouter(prefix="/workflows", tags=["workflows"])


class RunCampaignIn(BaseModel):
    business_description: str = ""
    platform: str = "instagram"
    platforms: list[str] | None = None
    post_format: str = "image"  # image | carrousel | reel | video | story
    image_provider: str = ""
    posts_per_week: int = 3
    weeks: int = 1
    start_date: str = ""
    image_count: int = 0
    carousel_count: int = 0
    video_count: int = 0
    format_plan: list[str] | None = None
    demo_mode: bool = False


class PublishPostIn(BaseModel):
    target_platforms: list[str] | None = None
    schedule_async: bool = False
    execute_now: bool = True


def _normalize_video_format(platform: str) -> str:
    return "video" if (platform or "").strip().lower() == "facebook" else "reel"


def _build_format_sequence(body: RunCampaignIn, platform_override: str | None = None) -> list[str]:
    plat = platform_override or body.platform
    if body.format_plan:
        cleaned = [f.strip().lower() for f in body.format_plan if f and f.strip()]
        if cleaned:
            return cleaned

    img_n = max(0, int(body.image_count or 0))
    car_n = max(0, int(body.carousel_count or 0))
    vid_n = max(0, int(body.video_count or 0))
    total = img_n + car_n + vid_n
    if total > 0:
        vid_fmt = _normalize_video_format(plat)
        if img_n > 1 and vid_n == 1 and car_n == 0:
            return ["image"] * (img_n - 1) + [vid_fmt] + ["image"]
        return ["image"] * img_n + ["carrousel"] * car_n + [vid_fmt] * vid_n

    return [body.post_format or "image"]


def _parse_slot_datetime(item: dict, fallback_date: str = "") -> datetime | None:
    raw_date = (item.get("scheduled_date") or fallback_date or "").strip()
    if not raw_date:
        return None
    raw_time = (item.get("recommended_time") or "18:00").strip()
    try:
        d = date.fromisoformat(raw_date[:10])
        hh, mm = 18, 0
        if ":" in raw_time:
            parts = raw_time.split(":")
            hh = max(0, min(23, int(parts[0])))
            mm = max(0, min(59, int(parts[1])))
        return datetime(d.year, d.month, d.day, hh, mm, tzinfo=timezone.utc)
    except Exception:
        return None


def _extract_embedded_json(user_prompt: str) -> dict:
    import re

    m = re.search(r"<<<\s*(\{.*?\})\s*>>>", user_prompt or "", re.DOTALL)
    if not m:
        return {}
    try:
        return json.loads(m.group(1))
    except Exception:
        return {}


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
    format_plan: list[str] | None = None,
    schedule_dates: list[str] | None = None,
):
    """Simulateur LLM contextuel adapte dynamiquement a l'entreprise et au plan hebdomadaire."""
    import re

    goal = (campaign_goal or "Developper la notoriete et l'engagement").strip()
    desc = (business_description or "Marque moderne et authentique").strip()
    fmt = post_format or ("carrousel" if platform == "instagram" else "image")
    plat = platform if platform in {"instagram", "facebook"} else "instagram"
    plan_formats = format_plan or [fmt]
    dates_list = schedule_dates or [datetime.now(timezone.utc).date().isoformat()] * len(plan_formats)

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

    pillars_cycle = ["Decouverte", "Coulisses & Savoir-Faire", "Offre & Engagement", "Conseils Pratiques"]
    times_cycle = ["10:00", "18:00", "12:30", "19:00"]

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
            items = []
            for idx, item_fmt in enumerate(plan_formats):
                pillar = pillars_cycle[idx % len(pillars_cycle)]
                d_str = dates_list[idx] if idx < len(dates_list) else dates_list[-1]
                t_str = times_cycle[idx % len(times_cycle)]
                angle_prefix = {
                    "Decouverte": "Presentation signature",
                    "Coulisses & Savoir-Faire": "Immersion dans les coulisses",
                    "Offre & Engagement": "Moment fort & invitation client",
                    "Conseils Pratiques": "Astuces & usages du quotidien",
                }.get(pillar, "Approche immersive")
                items.append({
                    "slot_index": idx + 1,
                    "scheduled_date": d_str,
                    "recommended_time": t_str,
                    "platform": plat,
                    "format": item_fmt,
                    "pillar": pillar,
                    "topic": f"{pillar} — {goal[:55]}",
                    "objective": "engagement" if idx % 2 == 0 else "notoriete",
                    "angle": f"{angle_prefix} ({item_fmt})",
                    "key_message": desc[:120],
                    "cta_direction": "Partagez et decouvrez l'offre cette semaine.",
                    "visual_brief": f"{scene_hint} · Focus {pillar.lower()} ({item_fmt})",
                })
            return json.dumps({
                "campaign_summary": f"Plan editorial ({len(items)} posts) axe sur : {goal}",
                "editorial_pillars": ["Decouverte", "Coulisses", "Offre"],
                "posting_cadence": f"{len(items)} publications planifiees sur la semaine",
                "start_date": dates_list[0],
                "posts_per_week": len(items),
                "weeks": 1,
                "items": items,
            })
        if "'content generation'" in s_low:
            cur = _extract_embedded_json(user)
            cur_fmt = cur.get("format") or fmt
            cur_plat = cur.get("platform") or plat
            cur_pillar = cur.get("pillar") or "Decouverte"
            cur_slot = cur.get("slot_index") or 1
            cur_date = cur.get("scheduled_date") or ""
            slot_headline = _word_cut(f"{inferred_brand} · {cur_pillar} #{cur_slot}", 46)
            return json.dumps({
                "platform": cur_plat if cur_plat in {"instagram", "facebook"} else plat,
                "format": cur_fmt,
                "title": slot_headline if len(plan_formats) > 1 else headline,
                "hook": f"[{cur_pillar}] Decouvrez l'essentiel signe {inferred_brand}",
                "caption": f"{desc[:150]}\n\nRendez-vous ({cur_date or 'cette semaine'}) : {goal}.",
                "cta": "Decouvrir maintenant",
                "hashtags": [f"#{re.sub(r'[^a-zA-Z0-9]', '', inferred_brand) or 'Marque'}", "#Nouveaute", f"#{cur_fmt.capitalize()}"],
                "keywords": [inferred_brand.lower(), "nouveaute", cur_pillar.lower()],
                "visual_prompt_hint": cur.get("visual_brief") or scene_hint,
                "language": "fr",
                "seo_notes": [],
            })
        if "'seo optimization'" in s_low:
            prev = _extract_embedded_json(user)
            prev_fmt = prev.get("format") or fmt
            prev_plat = prev.get("platform") or plat
            prev_title = prev.get("title") or headline
            clean_tag = "#" + (re.sub(r"[^a-zA-Z0-9]", "", inferred_brand) or "Marque")
            return json.dumps({
                "platform": prev_plat if prev_plat in {"instagram", "facebook"} else plat,
                "format": prev_fmt,
                "title": prev_title,
                "hook": prev.get("hook") or f"L'alliance parfaite entre style et qualite {inferred_brand}",
                "caption": prev.get("caption") or f"{desc[:160]}\n\nObjectif : {goal}.",
                "cta": "Partager & decouvrir" if prev_plat == "facebook" else "Enregistrer & decouvrir",
                "hashtags": [clean_tag, "#Nouveaute", "#Qualite", "#Inspiration"],
                "keywords": [inferred_brand.lower(), "nouveaute", "inspiration"],
                "visual_prompt_hint": prev.get("visual_prompt_hint") or scene_hint,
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


def _save_slot_post(
    db: Session,
    *,
    post_id: uuid.UUID,
    tenant_id: uuid.UUID,
    campaign_id: uuid.UUID,
    user_id: uuid.UUID,
    slot_item: dict,
    fallback_platform: str,
    fallback_format: str,
    fallback_date: str,
    fallback_title: str,
    state: dict,
) -> Post:
    draft = state.get("post_draft") or {}
    visual = state.get("visual_asset") or {}
    q_report = state.get("quality_report") or {}
    scheduled_at = _parse_slot_datetime(slot_item, fallback_date)

    post = Post(
        id=post_id,
        tenant_id=tenant_id,
        campaign_id=campaign_id,
        platform=slot_item.get("platform") or draft.get("platform") or fallback_platform,
        format=fallback_format or slot_item.get("format") or draft.get("format") or "image",
        title=draft.get("title") or fallback_title,
        caption=draft.get("caption") or "",
        cta=draft.get("cta") or "",
        hashtags=draft.get("hashtags") or [],
        quality_report=q_report,
        scheduled_at=scheduled_at,
        status="in_review",
        version=1,
    )
    db.add(post)
    db.flush()

    media_url = visual.get("video_url") or visual.get("image_url")
    media_kind = visual.get("media_type") or ("video" if post.format in {"video", "reel", "story"} else "image")
    if media_url:
        db.add(
            PostMedia(
                tenant_id=tenant_id,
                post_id=post.id,
                file_path=media_url,
                media_type=media_kind,
            )
        )

    db.add(
        Notification(
            tenant_id=tenant_id,
            user_id=user_id,
            message=f"Nouveau post ({post.format}) pret pour validation : '{post.title[:50]}'.",
        )
    )
    return post


@router.post("/campaigns/{campaign_id}/run")
def run_campaign_workflow(
    campaign_id: uuid.UUID,
    body: RunCampaignIn,
    user: User = Depends(require_roles("admin", "editor")),
    db: Session = Depends(get_db),
):
    """Lance l'orchestrateur LangGraph (1 ou plusieurs posts planifies sur la semaine) jusqu'au HITL."""
    campaign = db.scalar(
        select(Campaign).where(Campaign.id == campaign_id, Campaign.tenant_id == user.tenant_id)
    )
    if not campaign:
        raise HTTPException(404, "Campagne introuvable")

    profile_row = db.scalar(
        select(BrandProfile).where(BrandProfile.tenant_id == user.tenant_id)
    )
    memories = _load_relevant_memories(db, user.tenant_id, campaign.goal or campaign.name)

    target_platforms = [
        p.strip().lower()
        for p in (body.platforms or [body.platform])
        if p and p.strip().lower() in {"instagram", "facebook"}
    ] or ["instagram"]

    weeks_n = max(1, int(body.weeks or 1))
    if body.start_date.strip():
        try:
            start_dt = date.fromisoformat(body.start_date.strip()[:10])
        except ValueError as exc:
            raise HTTPException(400, f"start_date invalide '{body.start_date}' (attendu YYYY-MM-DD)") from exc
    else:
        start_dt = date.today()

    slot_specs: list[tuple[str, str, str]] = []
    for plat in target_platforms:
        plat_formats = _build_format_sequence(body, plat)
        plat_ppw = (
            max(1, (len(plat_formats) + weeks_n - 1) // weeks_n)
            if len(plat_formats) > 1
            else max(1, int(body.posts_per_week or 3))
        )
        plat_dates = _build_schedule_dates(start_dt, plat_ppw, weeks_n)
        if len(plat_dates) < len(plat_formats):
            plat_dates = _build_schedule_dates(start_dt, len(plat_formats), 1)
        for fmt_i, date_i in zip(plat_formats, plat_dates):
            slot_specs.append((plat, fmt_i, date_i))

    total_slots = len(slot_specs)
    formats = [s[1] for s in slot_specs]
    schedule_dates = [s[2] for s in slot_specs]
    posts_per_week_effective = (
        max(1, (total_slots + weeks_n - 1) // weeks_n)
        if total_slots > 1
        else max(1, int(body.posts_per_week or 3))
    )

    business_desc = (
        body.business_description
        or (profile_row.data.get("value_proposition") if profile_row and profile_row.data else "")
        or campaign.goal
        or campaign.name
    )
    provider_choice = body.image_provider or settings.image_provider

    first_plat, first_fmt, first_date = slot_specs[0]
    post_id_1 = uuid.uuid4()
    thread_id_1 = f"post:{post_id_1}"
    initial_state = {
        "tenant_id": str(user.tenant_id),
        "campaign_id": str(campaign.id),
        "post_id": str(post_id_1),
        "campaign_goal": campaign.goal or campaign.name,
        "business_description": business_desc,
        "start_date": start_dt.isoformat(),
        "posts_per_week": posts_per_week_effective,
        "weeks": weeks_n,
        "format_plan": formats,
        "brand_memory": memories,
        "target_platforms": [first_plat],
        "image_provider": provider_choice,
        "requested_format": first_fmt,
        "skip_llm_prompt": total_slots > 1,
    }
    if profile_row and profile_row.data:
        initial_state["brand_profile"] = profile_row.data

    use_demo = body.demo_mode or (
        not settings.llm_api_key and settings.llm_provider.lower() != "ollama"
    )
    saved_brand = (
        (profile_row.data or {}).get("brand_name", "")
        if profile_row and profile_row.data
        else ""
    )

    def _run_all_slots():
        res_1 = start_workflow(thread_id=thread_id_1, initial_state=initial_state)
        st_1 = res_1["state"]

        raw_plan = dict(st_1.get("content_plan") or {})
        raw_items = list(raw_plan.get("items") or [])
        normalized_items: list[dict] = []
        for idx, (plat_i, fmt_i, date_i) in enumerate(slot_specs):
            base_item = dict(raw_items[idx]) if idx < len(raw_items) else {
                "pillar": ["Decouverte", "Coulisses", "Offre", "Conseils"][idx % 4],
                "topic": f"{campaign.goal or campaign.name} — Publication #{idx + 1}",
                "objective": "engagement" if idx % 2 == 0 else "notoriete",
                "angle": f"Publication {fmt_i} planifiee #{idx + 1}",
                "key_message": business_desc[:120],
                "cta_direction": "Decouvrir l'offre et partager.",
                "visual_brief": f"{business_desc[:120]} ({fmt_i})",
            }
            base_item["slot_index"] = idx + 1
            base_item["scheduled_date"] = date_i
            base_item["recommended_time"] = base_item.get("recommended_time") or "18:00"
            base_item["platform"] = plat_i
            base_item["format"] = fmt_i
            normalized_items.append(base_item)

        normalized_plan = {
            **raw_plan,
            "start_date": start_dt.isoformat(),
            "posts_per_week": posts_per_week_effective,
            "weeks": weeks_n,
            "items": normalized_items,
        }

        slot_outputs = [(post_id_1, normalized_items[0], first_plat, first_fmt, first_date, res_1)]

        for idx in range(1, total_slots):
            plat_i, fmt_i, date_i = slot_specs[idx]
            slot_post_id = uuid.uuid4()
            slot_item = normalized_items[idx]
            slot_state = {
                "tenant_id": str(user.tenant_id),
                "campaign_id": str(campaign.id),
                "post_id": str(slot_post_id),
                "campaign_goal": campaign.goal or campaign.name,
                "business_description": business_desc,
                "brand_profile": st_1.get("brand_profile") or {},
                "research_report": st_1.get("research_report") or {},
                "content_plan": normalized_plan,
                "current_item": slot_item,
                "brand_memory": memories,
                "target_platforms": [plat_i],
                "image_provider": provider_choice,
                "requested_format": fmt_i,
                "skip_llm_prompt": True,
                "fast_quality_audit": True,
            }
            res_i = start_workflow(thread_id=f"post:{slot_post_id}", initial_state=slot_state)
            slot_outputs.append((slot_post_id, slot_item, plat_i, fmt_i, date_i, res_i))

        return st_1, normalized_plan, slot_outputs

    try:
        if use_demo:
            with _demo_llm_context(
                campaign.goal or campaign.name,
                business_desc,
                first_plat,
                first_fmt,
                brand_name_hint=saved_brand,
                format_plan=formats,
                schedule_dates=schedule_dates,
            ):
                st_1, normalized_plan, slot_outputs = _run_all_slots()
        else:
            st_1, normalized_plan, slot_outputs = _run_all_slots()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Erreur workflow IA : {exc}")

    if not profile_row and st_1.get("brand_profile"):
        bp = st_1["brand_profile"]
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

    db.add(
        ContentPlan(
            tenant_id=user.tenant_id,
            campaign_id=campaign.id,
            plan=normalized_plan,
        )
    )

    created_posts: list[Post] = []
    for slot_post_id, slot_item, slot_plat, slot_fmt, slot_date, res_i in slot_outputs:
        post_obj = _save_slot_post(
            db,
            post_id=slot_post_id,
            tenant_id=user.tenant_id,
            campaign_id=campaign.id,
            user_id=user.id,
            slot_item=slot_item,
            fallback_platform=slot_plat,
            fallback_format=slot_fmt,
            fallback_date=slot_date,
            fallback_title=campaign.name,
            state=res_i["state"],
        )
        created_posts.append(post_obj)

    campaign.status = "in_review"
    db.commit()
    for p in created_posts:
        db.refresh(p)

    serialized = [serialize_post(db, p) for p in created_posts]
    first_res = slot_outputs[0][5]
    first_visual = (first_res["state"].get("visual_asset") or {})

    return {
        "thread_id": thread_id_1,
        "interrupted": first_res["interrupted"],
        "next_nodes": first_res["next_nodes"],
        "demo_mode": use_demo,
        "content_plan": normalized_plan,
        "visual_asset": first_visual,
        "post": serialized[0],
        "posts": serialized,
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

    result = execute_post_publication(
        db,
        post,
        target_platforms=body.target_platforms or [post.platform],
        execute_now=body.execute_now,
        demo_context_fn=_demo_llm_context,
    )
    return {
        "mode": "sync",
        "publication_results": result["publication_results"],
        "analytics_report": result["analytics_report"],
        "recommendations": result["recommendations"],
        "post": serialize_post(db, post),
    }


@router.post("/scheduler/run-due")
def run_due_publications(
    user: User = Depends(require_roles("admin", "approver", "editor")),
    db: Session = Depends(get_db),
):
    """Publie immediatement tous les posts programmes dont la date (scheduled_at) est echue."""
    published = publish_due_scheduled_posts(db=db, tenant_id=user.tenant_id)
    return {"published_count": len(published), "published": published}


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
    """Indique au frontend si un LLM reel (ex. Groq), quel moteur visuel et quel mode Meta sont configures."""
    provider = settings.llm_provider.lower()
    llm_ok = bool(settings.llm_api_key) or provider == "ollama"
    return {
        "llm_configured": llm_ok,
        "llm_provider": provider if llm_ok else "demo",
        "image_provider": settings.image_provider,
        "meta_mock_mode": settings.meta_mock_mode,
    }
