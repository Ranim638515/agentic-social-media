import json
import pytest

from app.agents.business_understanding import business_understanding
from app.agents.content_generation import content_generation
from app.agents.research import research
from app.agents.seo_optimization import seo_optimization
from app.agents.strategy import strategy
from app.platform_limits import enforce_platform_limits, get_platform_spec, normalize_hashtags
from app.schemas import BrandProfile, ContentPlan, PostDraft, ResearchReport


BRAND_PROFILE = {
    "brand_name": "Olive & Co",
    "sector": "Cosmetiques naturels",
    "products_or_services": ["Savon a l'huile d'olive", "Baume hydratant"],
    "value_proposition": "Soins bio fabriques localement sans conservateurs",
    "audience": "Femmes 25-45 ans sensibles aux produits naturels",
    "tone": "Chaleureux, authentique et pedagogique",
    "languages": ["fr"],
    "visual_identity": {"colors": ["#556B2F", "#F5F5DC"], "style": "Minimaliste naturel"},
    "forbidden_claims": ["Guerison dermatologique garantie"],
}


def test_platform_limits_et_normalisation():
    spec_ig = get_platform_spec("Instagram")
    assert spec_ig.name == "instagram"
    assert spec_ig.supports_clickable_caption_links is False

    tags = normalize_hashtags(["bio", "#Bio", "  soin naturel  ", "", "#"], max_count=5)
    assert tags == ["#bio", "#soinnaturel"]

    clamped = enforce_platform_limits(
        platform="facebook",
        title="A" * 200,
        caption="Texte court",
        cta="Cliquez ici",
        hashtags=["t1", "t2", "t3", "t4", "t5", "t6"],
        prefer_recommended_hashtags=True,
    )
    assert len(clamped["title"]) == 150
    assert len(clamped["hashtags"]) == 5


def test_business_understanding_nominal(monkeypatch):
    payload = BrandProfile(**BRAND_PROFILE).model_dump()
    monkeypatch.setattr("app.llm_client.complete", lambda s, u: json.dumps(payload))

    res = business_understanding({
        "campaign_goal": "Notoriete",
        "business_description": "Olive & Co vend des savons et baumes bio a Tunis.",
    })
    assert res["brand_profile"]["brand_name"] == "Olive & Co"


def test_strategy_defauts_calendrier_et_current_item(monkeypatch):
    llm_plan = {
        "campaign_summary": "Plan sur 1 semaine axe transparence et routine naturelle.",
        "editorial_pillars": ["Education", "Coulisses"],
        "posting_cadence": "4 posts par semaine",
        "start_date": "1999-01-01",
        "posts_per_week": 99,
        "weeks": 99,
        "items": [
            {
                "slot_index": 99,
                "scheduled_date": "1999-01-01",
                "recommended_time": "18:00",
                "platform": "instagram",
                "format": "carrousel",
                "pillar": "Education",
                "topic": f"Sujet {i}",
                "objective": "engagement",
                "angle": "Pedagogique",
                "key_message": "Ingredients purs",
                "cta_direction": "Enregistrer le post",
                "visual_brief": "Fond beige minimaliste avec savon naturel",
            }
            for i in range(1, 5)
        ],
    }
    monkeypatch.setattr("app.llm_client.complete", lambda s, u: json.dumps(llm_plan))

    res = strategy({
        "campaign_goal": "Engagement Instagram",
        "brand_profile": BRAND_PROFILE,
        "start_date": "2026-12-07",
        "brand_memory": ["Les carrousels educatifs performent +30%"],
    })

    plan = ContentPlan.model_validate(res["content_plan"])
    assert plan.posts_per_week == 4
    assert plan.weeks == 1
    assert plan.start_date == "2026-12-07"
    assert [it.scheduled_date for it in plan.items] == [
        "2026-12-07",
        "2026-12-08",
        "2026-12-10",
        "2026-12-12",
    ]
    assert res["current_item"]["slot_index"] == 1


def test_strategy_date_invalide_leve_erreur():
    with pytest.raises(ValueError):
        strategy({"brand_profile": BRAND_PROFILE, "start_date": "07/12/2026"})


def test_content_generation_et_revision(monkeypatch):
    captured = {}
    draft_payload = {
        "platform": "instagram",
        "format": "carrousel",
        "title": "3 ingredients, zero compromis",
        "hook": "Savez-vous ce que touche votre peau chaque matin ?",
        "caption": "Notre savon a l'huile d'olive est fabrique localement sans conservateurs.",
        "cta": "Enregistrez ce carrousel pour votre prochaine routine !",
        "hashtags": ["CosmetiqueBio", "HuileDOlive"],
        "keywords": ["savon huile d'olive", "cosmetique naturel"],
        "visual_prompt_hint": "Savon artisanal sur lin beige",
        "language": "fr",
        "seo_notes": [],
    }

    def fake_complete(system: str, user: str) -> str:
        captured["user"] = user
        return json.dumps(draft_payload)

    monkeypatch.setattr("app.llm_client.complete", fake_complete)

    res = content_generation({
        "brand_profile": BRAND_PROFILE,
        "current_item": {
            "platform": "instagram",
            "format": "carrousel",
            "topic": "Composition du savon",
        },
        "decision": "revise",
        "quality_report": {"issues": ["CTA trop vague"]},
        "post_draft": {"title": "Ancien titre"},
    })

    draft = PostDraft.model_validate(res["post_draft"])
    assert draft.hashtags == ["#CosmetiqueBio", "#HuileDOlive"]
    assert "CTA trop vague" in captured["user"]


def test_seo_optimization_borne_hashtags_et_enrichit(monkeypatch):
    seo_payload = {
        "platform": "instagram",
        "format": "carrousel",
        "title": "Savon naturel a l'huile d'olive : 3 ingredients purs",
        "hook": "Savez-vous ce que touche votre peau chaque matin ?",
        "caption": "Decouvrez notre savon bio a l'huile d'olive fabrique localement.",
        "cta": "Enregistrez ce post et decouvrez la boutique via le lien en bio.",
        "hashtags": [f"tag{i}" for i in range(15)],
        "keywords": ["savon bio", "huile d'olive", "skinimalism"],
        "visual_prompt_hint": "",
        "language": "fr",
        "seo_notes": ["Ajout des mots-cles tendance et CTA adapte a Instagram"],
    }
    monkeypatch.setattr("app.llm_client.complete", lambda s, u: json.dumps(seo_payload))

    res = seo_optimization({
        "brand_profile": BRAND_PROFILE,
        "research_report": {"trending_keywords_and_topics": ["skinimalism", "savon bio"]},
        "post_draft": {
            "platform": "instagram",
            "title": "Titre initial",
            "caption": "Caption initiale",
            "cta": "Achetez",
            "visual_prompt_hint": "Savon artisanal sur lin beige",
        },
    })

    optimized = PostDraft.model_validate(res["post_draft"])
    assert len(optimized.hashtags) == 10  # plafond recommande Instagram
    assert all(tag.startswith("#") for tag in optimized.hashtags)
    assert optimized.visual_prompt_hint == "Savon artisanal sur lin beige"
    assert len(optimized.seo_notes) == 1


def test_pipeline_complet_ranim_enchaine(monkeypatch):
    """Simule l'enchainement complet des 5 agents de Ranim (1 -> 2 -> 3 -> 4 -> 6)."""
    responses = iter([
        BrandProfile(**BRAND_PROFILE).model_dump(),
        ResearchReport(
            audience_insights=["Transparence INCI"],
            trending_keywords_and_topics=["skinimalism", "cosmetique bio"],
        ).model_dump(),
        {
            "campaign_summary": "Semaine lancement",
            "editorial_pillars": ["Education"],
            "posting_cadence": "4/semaine",
            "start_date": "2026-12-07",
            "posts_per_week": 4,
            "weeks": 1,
            "items": [
                {
                    "slot_index": 1,
                    "scheduled_date": "2026-12-07",
                    "platform": "facebook",
                    "format": "image",
                    "pillar": "Education",
                    "topic": "Huile d'olive",
                    "objective": "notoriete",
                    "angle": "Savon pur",
                }
            ],
        },
        PostDraft(
            platform="facebook",
            title="Pourquoi l'huile d'olive ?",
            caption="Brouillon initial.",
            cta="Decouvrez notre gamme sur notre site.",
            hashtags=["OliveAndCo"],
        ).model_dump(),
        PostDraft(
            platform="facebook",
            title="Savon bio a l'huile d'olive : pourquoi le choisir ?",
            caption="Brouillon optimise pour le referencement Facebook.",
            cta="Cliquez sur le lien pour decouvrir la gamme.",
            hashtags=["OliveAndCo", "CosmetiqueBio", "Skinimalism"],
            keywords=["savon bio", "huile d'olive"],
            seo_notes=["Titre et CTA optimises pour Facebook"],
        ).model_dump(),
    ])
    monkeypatch.setattr("app.agents.research.search_web", lambda q, max_results=4: [])
    monkeypatch.setattr("app.llm_client.complete", lambda s, u: json.dumps(next(responses)))

    state = {
        "campaign_goal": "Notoriete",
        "business_description": "Olive & Co vend des cosmetiques naturels.",
        "start_date": "2026-12-07",
    }
    state.update(business_understanding(state))
    state.update(research(state))
    state.update(strategy(state))
    state.update(content_generation(state))
    state.update(seo_optimization(state))

    assert state["brand_profile"]["brand_name"] == "Olive & Co"
    assert "skinimalism" in state["research_report"]["trending_keywords_and_topics"]
    assert state["content_plan"]["posts_per_week"] == 4
    assert state["post_draft"]["platform"] == "facebook"
    assert state["post_draft"]["seo_notes"] == ["Titre et CTA optimises pour Facebook"]


def test_strategy_remplit_items_si_llm_renvoie_liste_vide(monkeypatch):
    monkeypatch.setattr(
        "app.llm_client.complete",
        lambda s, u: json.dumps({"campaign_summary": "Resume", "items": []}),
    )
    res = strategy({
        "campaign_goal": "Lancer huile olive",
        "brand_profile": BRAND_PROFILE,
        "start_date": "2026-12-08",
        "posts_per_week": 3,
        "weeks": 1,
        "target_platforms": ["facebook"],
        "format_plan": ["image", "video", "image"],
    })
    items = res["content_plan"]["items"]
    assert len(items) == 3
    assert [it["format"] for it in items] == ["image", "video", "image"]
    assert all(it["platform"] == "facebook" for it in items)
    assert res["current_item"]["slot_index"] == 1


def test_research_report_coerces_string_fields_into_lists():
    from app.schemas import ResearchReport

    rep = ResearchReport.model_validate({
        "sector_trends": "Clean beauty naturelle",
        "audience_insights": "Public cible: 25-45 ans, sensibilite bio",
        "content_angles": {"pillar": "Education", "idea": "Routine eclat", "platforms": "facebook, instagram"},
        "seasonal_or_timely_hooks": "Printemps; Nouveaute ete",
        "trending_keywords_and_topics": "bio, serum, naturel",
    })
    assert isinstance(rep.audience_insights, list) and len(rep.audience_insights) == 2
    assert isinstance(rep.seasonal_or_timely_hooks, list) and len(rep.seasonal_or_timely_hooks) == 2
    assert rep.sector_trends[0].title == "Clean beauty naturelle"
    assert rep.content_angles[0].platforms == ["facebook", "instagram"]
