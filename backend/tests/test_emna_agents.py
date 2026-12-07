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


def test_visual_generation_video_mp4_reel(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))

    res_reel = visual_generation({
        "tenant_id": "tenant_video",
        "brand_profile": BRAND_PROFILE,
        "requested_format": "reel",
        "post_draft": {
            "platform": "instagram",
            "format": "reel",
            "title": "Routine Eclat en 30 secondes",
            "hook": "Decouvrez le rituel naturel du matin",
            "cta": "Enregistrez ce Reel",
        },
    })
    asset = VisualAsset.model_validate(res_reel["visual_asset"])
    assert asset.status == "ready"
    assert asset.media_type == "video"
    assert asset.aspect_ratio == "9:16"
    assert asset.duration_seconds > 0
    assert asset.video_url.endswith(".mp4")
    assert Path(asset.file_path).exists()
    assert Path(asset.file_path).stat().st_size > 1000
    # Verifier aussi la publication video sur Meta (sandbox)
    pub_res = publishing({
        "approval_status": "approved",
        "approved_version": 1,
        "target_platforms": ["instagram", "facebook"],
        "execute_now": True,
        "post_draft": {"platform": "instagram", "format": "reel", "caption": "Reel test"},
        "visual_asset": res_reel["visual_asset"],
    })
    assert all(r["status"] == "published" for r in pub_res["publication_results"]["results"])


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


def test_groq_client_et_visual_prompt_crafting(tmp_path, monkeypatch):
    from app import llm_client

    monkeypatch.setattr(settings, "llm_provider", "groq")
    monkeypatch.setattr(settings, "llm_api_key", "gsk_test_key")
    monkeypatch.setattr(settings, "llm_model", "")
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))
    monkeypatch.setattr(settings, "image_provider", "local")

    called = {}

    class FakeResp:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps({
                                "image_prompt": "Editorial 50mm photo of artisan pistachio croissant on travertine table, morning sunlight, no text",
                                "video_scene_1_prompt": "Warm sunlit bakery counter wide shot, no text",
                                "video_scene_2_prompt": "Close-up pistachio cream pastry drizzle, no text",
                            })
                        }
                    }
                ]
            }

    def fake_post(url, headers=None, json=None, timeout=None):
        called["url"] = url
        called["model"] = json["model"]
        return FakeResp()

    monkeypatch.setattr("app.llm_client.httpx.post", fake_post)

    res = visual_generation({
        "tenant_id": "tenant_groq",
        "brand_profile": BRAND_PROFILE,
        "post_draft": {"platform": "instagram", "format": "image", "title": "Croissant Pistache"},
    })
    assert called["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert called["model"] == "openai/gpt-oss-120b"
    assert "pistachio croissant" in res["visual_asset"]["prompt_used"]


def test_together_flux_free_image_generation(tmp_path, monkeypatch):
    import base64
    import io
    from PIL import Image

    monkeypatch.setattr(settings, "together_api_key", "together_test_token")
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))

    buf = io.BytesIO()
    Image.new("RGB", (512, 512), (45, 106, 79)).save(buf, format="PNG")
    b64_img = base64.b64encode(buf.getvalue()).decode("ascii")

    called = {}

    class FakeResp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"data": [{"b64_json": b64_img}]}

    def fake_post(url, headers=None, json=None, timeout=None):
        called["url"] = url
        called["model"] = json["model"]
        return FakeResp()

    monkeypatch.setattr("app.tools.image_generator.httpx.post", fake_post)

    res = visual_generation({
        "tenant_id": "tenant_together",
        "image_provider": "together",
        "brand_profile": BRAND_PROFILE,
        "post_draft": {"platform": "instagram", "format": "image", "title": "Soin Bio FLUX"},
    })
    assert res["visual_asset"]["status"] == "ready"
    assert res["visual_asset"]["provider"] == "together"
    assert called["url"] == "https://api.together.xyz/v1/images/generations"
    assert "FLUX.1-schnell-Free" in called["model"]
    assert Path(res["visual_asset"]["file_path"]).exists()


def test_fal_pro_image_and_video_generation(tmp_path, monkeypatch):
    import io
    from PIL import Image

    monkeypatch.setattr(settings, "fal_api_key", "fal_test_key")
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))

    buf = io.BytesIO()
    Image.new("RGB", (512, 512), (20, 90, 60)).save(buf, format="PNG")
    img_bytes = buf.getvalue()
    fake_mp4 = b"\x00\x00\x00\x20ftypisom_fake_mp4_video_bytes" + b"0" * 512

    class FakeResp:
        def __init__(self, payload=None, content=b"", status_code=200):
            self._payload = payload or {}
            self.content = content
            self.status_code = status_code

        def raise_for_status(self):
            pass

        def json(self):
            return self._payload

    def fake_post(url, headers=None, json=None, timeout=None):
        if "fal.run/" in url and "queue." not in url:
            return FakeResp({"images": [{"url": "https://cdn.fal.test/hero.png"}]})
        if "queue.fal.run/" in url:
            return FakeResp({
                "status_url": "https://queue.fal.test/status",
                "response_url": "https://queue.fal.test/result",
            })
        raise AssertionError(f"Unexpected POST {url}")

    def fake_get(url, headers=None, timeout=None, follow_redirects=None):
        if url == "https://cdn.fal.test/hero.png":
            return FakeResp(content=img_bytes)
        if url == "https://queue.fal.test/status":
            return FakeResp({"status": "COMPLETED"})
        if url == "https://queue.fal.test/result":
            return FakeResp({"video": {"url": "https://cdn.fal.test/reel.mp4"}})
        if url == "https://cdn.fal.test/reel.mp4":
            return FakeResp(content=fake_mp4)
        raise AssertionError(f"Unexpected GET {url}")

    monkeypatch.setattr("app.tools.image_generator.httpx.post", fake_post)
    monkeypatch.setattr("app.tools.image_generator.httpx.get", fake_get)
    monkeypatch.setattr("app.tools.video_generator.httpx.post", fake_post)
    monkeypatch.setattr("app.tools.video_generator.httpx.get", fake_get)

    res = visual_generation({
        "tenant_id": "tenant_fal",
        "image_provider": "fal",
        "requested_format": "reel",
        "brand_profile": BRAND_PROFILE,
        "post_draft": {"platform": "instagram", "format": "reel", "title": "Reel Studio Pro"},
    })
    asset = res["visual_asset"]
    assert asset["status"] == "ready"
    assert asset["media_type"] == "video"
    assert asset["video_url"].endswith(".mp4")
    assert Path(asset["file_path"]).exists()


def test_groq_429_rotation_vers_modele_suivant(monkeypatch):
    import httpx
    from app import llm_client

    monkeypatch.setattr(settings, "llm_provider", "groq")
    monkeypatch.setattr(settings, "llm_api_key", "gsk_test")
    monkeypatch.setattr(settings, "llm_model", "openai/gpt-oss-120b")

    models_tried = []

    class FakeResp:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)
            self.headers = {}

        def raise_for_status(self):
            if self.status_code >= 400:
                req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
                raise httpx.HTTPStatusError("err", request=req, response=self)

        def json(self):
            return self._payload

    def fake_post(url, headers=None, json=None, timeout=None):
        models_tried.append(json["model"])
        if len(models_tried) == 1:
            return FakeResp(429, {"error": {"message": "Rate limit reached. Please try again in 2s."}})
        return FakeResp(200, {"choices": [{"message": {"content": '{"ok": true}'}}]})

    monkeypatch.setattr("app.llm_client.httpx.post", fake_post)
    out = llm_client.complete("sys", "usr")
    assert '"ok": true' in out
    assert len(models_tried) == 2
    assert models_tried[0] == "openai/gpt-oss-120b"
    assert models_tried[1] != "openai/gpt-oss-120b"


def test_pollinations_402_retry_after_et_smart_truncate(monkeypatch):
    import io
    from PIL import Image
    from app.tools.image_generator import _smart_truncate, fetch_pollinations_raw_image

    assert _smart_truncate("Promouvoir notre serum bio eclat et engager l'audience", 35) == "Promouvoir notre serum bio eclat et"

    buf = io.BytesIO()
    Image.new("RGB", (640, 640), (30, 80, 50)).save(buf, format="JPEG")
    jpg_bytes = buf.getvalue()

    calls = {"count": 0}
    slept = []

    class FakeResp:
        def __init__(self, status_code, headers, content=b"", text=""):
            self.status_code = status_code
            self.headers = headers
            self.content = content
            self.text = text

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

    def fake_get(url, timeout=None, follow_redirects=None):
        calls["count"] += 1
        if calls["count"] == 1:
            return FakeResp(
                402,
                {"content-type": "application/json"},
                text='{"error":{"code":"FREE_LIMIT","message":"Retry after 2s"}}',
            )
        return FakeResp(200, {"content-type": "image/jpeg"}, content=jpg_bytes)

    monkeypatch.setattr("app.tools.image_generator.httpx.get", fake_get)
    monkeypatch.setattr("app.tools.image_generator.time.sleep", lambda s: slept.append(s))

    img = fetch_pollinations_raw_image("Minimalist green glass serum bottle", 1024, 1024, seed=42)
    assert img.size == (640, 640)
    assert calls["count"] == 2
    assert slept == [3.0]


def test_openai_400_bascule_automatique_vers_pollinations_ou_local(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))
    monkeypatch.setattr(settings, "image_api_key", "sk-proj-test")

    class FakeErrResp:
        status_code = 400
        text = '{"error":{"message":"The model dall-e-3 does not exist"}}'

        def json(self):
            return {"error": {"message": "The model dall-e-3 does not exist"}}

    monkeypatch.setattr("app.tools.image_generator.httpx.post", lambda *a, **k: FakeErrResp())
    monkeypatch.setattr("app.tools.image_generator.httpx.get", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("offline")))

    res = visual_generation({
        "tenant_id": "tenant_openai_fallback",
        "image_provider": "openai",
        "brand_profile": BRAND_PROFILE,
        "post_draft": {"platform": "instagram", "format": "image", "title": "Soin Naturel"},
    })
    asset = res["visual_asset"]
    assert asset["status"] == "ready"
    assert asset["provider"] == "local"
    assert Path(asset["file_path"]).exists()


def test_groq_400_json_validate_retry_sans_response_format(monkeypatch):
    from app import llm_client

    monkeypatch.setattr(settings, "llm_provider", "groq")
    monkeypatch.setattr(settings, "llm_api_key", "gsk_test")
    monkeypatch.setattr(settings, "llm_model", "qwen/qwen3.8-27b")

    payloads = []

    class FakeResp:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)
            self.headers = {}

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

        def json(self):
            return self._payload

    def fake_post(url, headers=None, json=None, timeout=None):
        payloads.append(json)
        if len(payloads) == 1:
            return FakeResp(400, {"error": {"message": "Failed to generate JSON", "code": "json_validate_failed"}})
        return FakeResp(200, {"choices": [{"message": {"content": "<think>raisonnement</think>\n{\"ok\": true}"}}]})

    monkeypatch.setattr("app.llm_client.httpx.post", fake_post)
    raw = llm_client.complete("sys", "usr")
    assert '"ok": true' in llm_client._extract_json(raw)
    assert "response_format" in payloads[0]
    assert "response_format" not in payloads[1]


def test_groq_429_choisit_attente_minimale_entre_modeles(monkeypatch):
    from app import llm_client

    monkeypatch.setattr(settings, "llm_provider", "groq")
    monkeypatch.setattr(settings, "llm_api_key", "gsk_test")
    monkeypatch.setattr(settings, "llm_model", "openai/gpt-oss-120b")

    models_tried = []
    slept = []

    class FakeResp:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)
            self.headers = {}

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

        def json(self):
            return self._payload

    waits = {
        "openai/gpt-oss-120b": "Please try again in 4s",
        "openai/gpt-oss-20b": "Please try again in 12s",
        "allam-2-7b": "Please try again in 20s",
        "qwen/qwen3.8-27b": "Please try again in 34s",
    }

    def fake_post(url, headers=None, json=None, timeout=None):
        m = json["model"]
        models_tried.append(m)
        if len(models_tried) <= 4:
            return FakeResp(429, {"error": {"message": waits[m]}})
        return FakeResp(200, {"choices": [{"message": {"content": '{"ok": true}'}}]})

    monkeypatch.setattr("app.llm_client.httpx.post", fake_post)
    monkeypatch.setattr("app.llm_client.time.sleep", lambda s: slept.append(s))

    out = llm_client.complete("sys", "usr")
    assert '"ok": true' in out
    assert slept == [4.5]
    assert models_tried[-1] == "openai/gpt-oss-120b"
