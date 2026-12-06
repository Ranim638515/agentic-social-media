import json
from pathlib import Path

import pytest

from app.agents.analytics import analytics
from app.agents.learning import learning
from app.agents.publishing import publishing
from app.agents.quality_control import quality_control
from app.agents.visual_generation import visual_generation
from app.config import settings
from app.schemas import AnalyticsReport, LearningReport, QualityReport, VisualAsset
from app.security import decrypt_token, encrypt_token


BRAND_PROFILE = {
    "brand_name": "Olive & Co",
    "sector": "Cosmetiques naturels",
    "audience": "Femmes 25-45 ans",
    "tone": "Chaleureux et pedagogique",
    "languages": ["fr"],
    "visual_identity": {"colors": ["#556B2F", "#F5F5DC"], "style": "Minimaliste naturel"},
    "forbidden_claims": ["guerison garantie"],
}


def test_encrypt_decrypt_token():
    raw = "EAAGm0PX4ZCpsBA_secret_meta_token"
    enc = encrypt_token(raw)
    assert enc and enc != raw
    assert decrypt_token(enc) == raw


def test_visual_generation_formats_et_fichier(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))
    monkeypatch.setattr(settings, "image_provider", "local")

    res_ig = visual_generation({
        "tenant_id": "tenant_test",
        "brand_profile": BRAND_PROFILE,
        "post_draft": {
            "platform": "instagram",
            "format": "carrousel",
            "title": "3 bienfaits de l'huile d'olive",
            "hook": "Un secret naturel pour votre peau",
            "visual_prompt_hint": "Savon artisanal sur lin beige",
        },
    })
    asset = VisualAsset.model_validate(res_ig["visual_asset"])
    assert asset.status == "ready"
    assert asset.aspect_ratio == "4:5"
    assert asset.width == 1080 and asset.height == 1350
    assert Path(asset.file_path).exists()


def test_visual_generation_echec_gere(monkeypatch):
    monkeypatch.setattr(settings, "image_provider", "local")

    def boom(**kwargs):
        raise RuntimeError("Service image indisponible")

    monkeypatch.setattr("app.agents.visual_generation.generate_local_branded_image", boom)
    res = visual_generation({
        "tenant_id": "tenant_test",
        "brand_profile": BRAND_PROFILE,
        "post_draft": {"platform": "instagram", "format": "image", "title": "Test"},
    }, max_retries=1)
    assert res["visual_asset"]["status"] == "failed"
    assert "indisponible" in res["visual_asset"]["error"]


def test_quality_control_detecte_forbidden_claim_et_plafond(monkeypatch):
    llm_ok = QualityReport(
        score=90,
        brand_alignment=90,
        factual_accuracy=True,
        meta_compliance=True,
        visual_coherence=90,
        issues=[],
        decision="accept",
    ).model_dump()
    monkeypatch.setattr("app.llm_client.complete", lambda s, u: json.dumps(llm_ok))

    # 1. Forbidden claim force decision='revise'
    res = quality_control({
        "brand_profile": BRAND_PROFILE,
        "post_draft": {
            "platform": "instagram",
            "title": "Soin miracle",
            "caption": "Ce baume offre une guerison garantie en 24h.",
            "cta": "Achetez",
            "hashtags": ["#Bio"],
        },
        "visual_asset": {"status": "ready", "colors_used": ["#556B2F"]},
        "revision_count": 0,
    })
    assert res["decision"] == "revise"
    assert res["revision_count"] == 1
    assert res["revision_target"] == "content"

    # 2. Plafond atteint -> escalade HITL (accept) pour eviter boucle infinie
    res_max = quality_control({
        "brand_profile": BRAND_PROFILE,
        "post_draft": {
            "platform": "instagram",
            "title": "Soin miracle",
            "caption": "Ce baume offre une guerison garantie en 24h.",
            "cta": "Achetez",
            "hashtags": ["#Bio"],
        },
        "visual_asset": {"status": "ready", "colors_used": ["#556B2F"]},
        "revision_count": settings.max_quality_revisions,
    })
    assert res_max["decision"] == "accept"
    assert "Escalade HITL" in res_max["quality_report"]["revision_instructions"]


def test_publishing_refuse_si_non_approuve():
    with pytest.raises(PermissionError):
        publishing({
            "approval_status": "revision",
            "approved_version": 1,
            "post_draft": {"platform": "instagram", "caption": "Test"},
        })


def test_publishing_plateformes_separees_puis_analytics_et_learning(monkeypatch):
    monkeypatch.setattr("app.llm_client.complete", lambda s, u: json.dumps({
        "top_performing_formats": ["carrousel"],
        "top_performing_pillars": ["Education"],
        "recommendations": [
            {
                "category": "format",
                "insight": "Fort engagement sur Instagram.",
                "recommendation": "Continuer les carrousels educatifs.",
                "confidence": 0.9,
                "applicable_platforms": ["instagram"],
            }
        ],
        "memory_summary": "Les carrousels educatifs performent tres bien sur Instagram.",
    }))

    state = {
        "post_id": "post-123",
        "campaign_id": "camp-1",
        "approval_status": "approved",
        "approved_version": 2,
        "target_platforms": ["instagram", "facebook"],
        "execute_now": True,
        "current_item": {"format": "carrousel", "pillar": "Education"},
        "post_draft": {
            "platform": "instagram",
            "format": "carrousel",
            "title": "Routine naturelle",
            "caption": "Hydratez votre peau naturellement.",
            "cta": "Lien en bio",
            "hashtags": ["#Bio", "#Soins"],
        },
        "visual_asset": {"image_url": "/media/test.png"},
        "social_accounts": {
            "instagram": {"external_id": "ig_ok_1", "access_token": "test_token"},
            "facebook": {"external_id": "force_error", "access_token": "test_token"},
        },
    }

    pub_res = publishing(state)
    results = pub_res["publication_results"]["results"]
    assert len(results) == 2
    assert results[0]["platform"] == "instagram" and results[0]["status"] == "published"
    assert results[1]["platform"] == "facebook" and results[1]["status"] == "failed"

    state.update(pub_res)
    a_res = analytics(state)
    report = AnalyticsReport.model_validate(a_res["analytics_report"])
    assert len(report.platforms) == 1
    assert report.total_reach > 0

    state.update(a_res)
    l_res = learning(state)
    l_report = LearningReport.model_validate(l_res["recommendations"])
    assert l_report.top_performing_formats == ["carrousel"]
    assert len(l_res["brand_memory"]) == 1
    assert len(l_res["brand_memory"][0]["embedding"]) == 64
