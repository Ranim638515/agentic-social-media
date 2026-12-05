import json
import pytest

from app.agents import business_understanding  # verifie que BrandProfile existe bien dans app.schemas
from app.agents.research import research
from app.schemas import ResearchReport


SAMPLE_BRAND_PROFILE = {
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

VALID_LLM_JSON = {
    "sector_trends": [
        {
            "title": "Routine minimaliste (skinimalism)",
            "description": "Les utilisatrices privilegient des routines courtes avec peu d'ingredients.",
            "why_relevant": "Met en valeur les formules simples sans conservateurs d'Olive & Co.",
            "source_url": "https://example.com/skinimalism",
        }
    ],
    "audience_insights": [
        "Recherche de transparence sur la liste INCI et l'origine locale des ingredients."
    ],
    "content_angles": [
        {
            "pillar": "Education & transparence",
            "idea": "Decoder 3 ingredients cles du savon a l'huile d'olive en 30 secondes",
            "format": "reel",
            "hook": "Savez-vous vraiment ce que contient votre savon quotidien ?",
            "platforms": ["instagram", "facebook"],
        }
    ],
    "seasonal_or_timely_hooks": ["Routine hydratation avant l'hiver"],
    "trending_keywords_and_topics": ["skinimalism", "cosmetique bio", "huile d'olive"],
    "competitor_opportunities": ["Montrer les coulisses de fabrication artisanale"],
    "sources": ["https://example.com/skinimalism"],
}


def test_research_vide_leve_erreur():
    with pytest.raises(ValueError):
        research({})


def test_research_sans_tavily_avec_brand_profile(monkeypatch):
    captured = {}

    def fake_complete(system: str, user: str) -> str:
        captured["system"] = system
        captured["user"] = user
        return json.dumps(VALID_LLM_JSON)

    monkeypatch.setattr("app.agents.research.search_web", lambda q, max_results=4: [])
    monkeypatch.setattr("app.llm_client.complete", fake_complete)

    result = research({
        "campaign_goal": "Augmenter la notoriete Instagram",
        "brand_profile": SAMPLE_BRAND_PROFILE,
    })

    assert "research_report" in result
    validated = ResearchReport.model_validate(result["research_report"])
    assert validated.sector_trends[0].title == "Routine minimaliste (skinimalism)"
    assert validated.content_angles[0].format == "reel"
    assert "Cosmetiques naturels" in captured["user"]
    assert "Aucun resultat de recherche web externe" in captured["user"]


def test_research_avec_resultats_web_dedupliques(monkeypatch):
    captured = {}

    def fake_search(query: str, max_results: int = 4) -> list[dict]:
        return [
            {
                "title": "Tendances cosmetique bio 2026",
                "url": "https://example.com/skinimalism",
                "content": "Le skinimalism continue de dominer Instagram.",
            }
        ]

    def fake_complete(system: str, user: str) -> str:
        captured["user"] = user
        return json.dumps(VALID_LLM_JSON)

    monkeypatch.setattr("app.agents.research.search_web", fake_search)
    monkeypatch.setattr("app.llm_client.complete", fake_complete)

    result = research({
        "campaign_goal": "Lancement baume hydratant",
        "brand_profile": SAMPLE_BRAND_PROFILE,
    })

    assert captured["user"].count("https://example.com/skinimalism") == 1
    assert result["research_report"]["sources"] == ["https://example.com/skinimalism"]


def test_research_fallback_business_description(monkeypatch):
    monkeypatch.setattr("app.agents.research.search_web", lambda q, max_results=4: [])
    monkeypatch.setattr("app.llm_client.complete", lambda s, u: json.dumps(VALID_LLM_JSON))

    result = research({
        "business_description": "Atelier artisanal de cosmetiques naturels a Tunis",
        "campaign_goal": "Gagner des abonnes",
    })

    assert len(result["research_report"]["content_angles"]) == 1
    assert hasattr(business_understanding, "business_understanding")
