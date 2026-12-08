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
    }

    def fake_post(url, headers=None, json=None, timeout=None):
        m = json["model"]
        models_tried.append(m)
        if len(models_tried) <= len(llm_client.GROQ_FALLBACK_MODELS):
            return FakeResp(429, {"error": {"message": waits.get(m, "Please try again in 20s")}})
        return FakeResp(200, {"choices": [{"message": {"content": '{"ok": true}'}}]})

    monkeypatch.setattr("app.llm_client.httpx.post", fake_post)
    monkeypatch.setattr("app.llm_client.time.sleep", lambda s: slept.append(s))

    out = llm_client.complete("sys", "usr")
    assert '"ok": true' in out
    assert slept == [4.5]
    assert models_tried[-1] == "openai/gpt-oss-120b"


def test_comfyui_kaggle_image_generation(tmp_path, monkeypatch):
    import io
    from PIL import Image

    monkeypatch.setattr(settings, "media_dir", str(tmp_path))
    monkeypatch.setattr(settings, "comfyui_url", "https://kaggle-demo.trycloudflare.com")
    monkeypatch.setattr(settings, "comfyui_image_ckpt", "")

    buf = io.BytesIO()
    Image.new("RGB", (768, 768), (22, 100, 68)).save(buf, format="PNG")
    png_bytes = buf.getvalue()

    class FakeResp:
        def __init__(self, payload=None, content=b"", status_code=200):
            self._payload = payload or {}
            self.content = content
            self.status_code = status_code
            self.text = json.dumps(self._payload)

        def raise_for_status(self):
            pass

        def json(self):
            return self._payload

    def fake_get(url, params=None, timeout=None, follow_redirects=None):
        if "/object_info/CheckpointLoaderSimple" in url:
            return FakeResp({"CheckpointLoaderSimple": {"input": {"required": {"ckpt_name": [["sd_xl_turbo_1.0_fp16.safetensors"]]}}}})
        if "/history/prompt-123" in url:
            return FakeResp({"prompt-123": {"status": {"status_str": "success"}, "outputs": {"7": {"images": [{"filename": "social_ai_00001_.png", "subfolder": "", "type": "output"}]}}}})
        if "/view" in url:
            return FakeResp(content=png_bytes)
        raise AssertionError(f"Unexpected GET {url}")

    def fake_post(url, json=None, timeout=None, follow_redirects=None):
        assert "/prompt" in url
        assert json["prompt"]["1"]["inputs"]["ckpt_name"] == "sd_xl_turbo_1.0_fp16.safetensors"
        return FakeResp({"prompt_id": "prompt-123"})

    monkeypatch.setattr("app.tools.comfyui_client.httpx.get", fake_get)
    monkeypatch.setattr("app.tools.comfyui_client.httpx.post", fake_post)

    res = visual_generation({
        "tenant_id": "tenant_kaggle",
        "image_provider": "comfyui",
        "brand_profile": BRAND_PROFILE,
        "post_draft": {"platform": "instagram", "format": "image", "title": "Soin Botanique Kaggle"},
    })
    asset = res["visual_asset"]
    assert asset["status"] == "ready"
    assert asset["provider"] == "comfyui"
    assert Path(asset["file_path"]).exists()


def test_creatomate_video_et_template_modifications(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))
    monkeypatch.setattr(settings, "creatomate_api_key", "creatomate_test_key")
    monkeypatch.setattr(settings, "creatomate_template_id", "f3511ebb-2122-4695-b63d-1e5a5ca34566")

    captured = {}

    class FakeResp:
        def __init__(self, payload=None, content=b"", status_code=200):
            self._payload = payload
            self.content = content
            self.status_code = status_code
            self.text = json.dumps(payload or {})

        def raise_for_status(self):
            pass

        def json(self):
            return self._payload

    def fake_post(url, headers=None, json=None, timeout=None):
        captured["payload"] = json
        return FakeResp([{"id": "render-99", "status": "planned"}])

    def fake_get(url, headers=None, timeout=None, follow_redirects=None):
        if "/v2/templates/" in url:
            return FakeResp({"source": {"elements": [{"name": "Text-1"}, {"name": "Text-2"}, {"name": "Video"}]}})
        if url.endswith("/render-99"):
            return FakeResp({"id": "render-99", "status": "succeeded", "url": "https://cdn.creatomate.test/out.mp4"})
        if url == "https://cdn.creatomate.test/out.mp4":
            return FakeResp(content=b"\x00\x00\x00\x20ftypisom_creatomate_mp4" + b"0" * 512)
        raise AssertionError(f"Unexpected GET {url}")

    monkeypatch.setattr("app.tools.creatomate_client.httpx.post", fake_post)
    monkeypatch.setattr("app.tools.creatomate_client.httpx.get", fake_get)

    res = visual_generation({
        "tenant_id": "tenant_creatomate",
        "image_provider": "creatomate",
        "requested_format": "reel",
        "brand_profile": BRAND_PROFILE,
        "post_draft": {"platform": "instagram", "format": "reel", "title": "Serum Bio Eclat", "cta": "Decouvrir"},
    })
    asset = res["visual_asset"]
    assert asset["status"] == "ready"
    assert asset["media_type"] == "video"
    assert asset["provider"] == "creatomate_video_mp4"
    assert Path(asset["file_path"]).exists()
    assert captured["payload"]["template_id"] == "f3511ebb-2122-4695-b63d-1e5a5ca34566"
    mods = captured["payload"]["modifications"]
    assert mods["Video.source"] == "https://creatomate.com/files/assets/7347c3b7-e1a8-4439-96f1-f3dfc95c3d28"
    assert "OLIVE & CO" in mods["Text-1.text"]
    assert "Serum Bio Eclat" in mods["Text-2.text"]
    assert "[size 150%]Decouvrir[/size]" in mods["Text-2.text"]


def test_research_report_accepte_faute_frappe_pilliar():
    from app.schemas import ResearchReport

    report = ResearchReport.model_validate({
        "content_angles": [
            {"pilliar": "Education", "idea": "Astuce bio", "format": "reel", "hook": "Saviez-vous ?"}
        ]
    })
    assert report.content_angles[0].pillar == "Education"


def test_creatomate_product_spotlight_remplit_tous_les_champs(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))
    monkeypatch.setattr(settings, "creatomate_api_key", "creatomate_test_key")
    monkeypatch.setattr(settings, "creatomate_template_id", "d9701466-40e5-48a4-a7cf-941806b24454")
    monkeypatch.setattr("app.tools.creatomate_client._find_public_product_image_url", lambda q: "https://cdn.example.com/serum.jpg")

    captured = {}

    class FakeResp:
        def __init__(self, payload=None, content=b"", status_code=200):
            self._payload = payload
            self.content = content
            self.status_code = status_code
            self.text = json.dumps(payload or {})

        def raise_for_status(self):
            pass

        def json(self):
            return self._payload

    def fake_post(url, headers=None, json=None, timeout=None):
        captured["payload"] = json
        return FakeResp([{"id": "render-prod-1", "status": "planned"}])

    def fake_get(url, headers=None, timeout=None, follow_redirects=None):
        if "/v2/templates/" in url:
            return FakeResp({
                "source": {
                    "elements": [
                        {
                            "type": "composition",
                            "name": "Scene-Close",
                            "elements": [
                                {"name": "Logo"},
                                {"name": "Badge"},
                                {"name": "Product-Name"},
                                {"name": "Product-Image"},
                                {"name": "Product-Description"},
                                {"name": "Price"},
                                {"name": "CTA"},
                            ],
                        }
                    ]
                }
            })
        if url.endswith("/render-prod-1"):
            return FakeResp({"id": "render-prod-1", "status": "succeeded", "url": "https://cdn.creatomate.test/spotlight.mp4"})
        if url == "https://cdn.creatomate.test/spotlight.mp4":
            return FakeResp(content=b"\x00\x00\x00\x20ftypisom_spotlight" + b"0" * 512)
        raise AssertionError(f"Unexpected GET {url}")

    monkeypatch.setattr("app.tools.creatomate_client.httpx.post", fake_post)
    monkeypatch.setattr("app.tools.creatomate_client.httpx.get", fake_get)

    res = visual_generation({
        "tenant_id": "tenant_spotlight",
        "image_provider": "creatomate",
        "requested_format": "reel",
        "current_item": {"pillar": "Nouveaute"},
        "brand_profile": {**BRAND_PROFILE, "products_or_services": ["Serum Eclat Bio 30ml"]},
        "post_draft": {
            "platform": "instagram",
            "format": "reel",
            "title": "Serum Eclat Bio",
            "caption": "Formule botanique concentree a 49 EUR pour sublimer votre peau.",
            "cta": "Commander maintenant",
        },
    })
    assert res["visual_asset"]["status"] == "ready"
    mods = captured["payload"]["modifications"]
    assert mods["Badge.text"] == "Nouveaute"
    assert mods["Product-Name.text"] == "Serum Eclat Bio 30ml"
    assert mods["Product-Image.source"] == "https://cdn.example.com/serum.jpg"
    assert "Formule botanique" in mods["Product-Description.text"]
    assert mods["Price.text"] == "49 EUR"
    assert mods["CTA.text"] == "Commander maintenant"


def test_groq_context_length_exceeded_rotates_model_and_truncates(monkeypatch):
    from app import llm_client

    monkeypatch.setattr(settings, "llm_provider", "groq")
    monkeypatch.setattr(settings, "llm_api_key", "gsk_test_key")
    monkeypatch.setattr(settings, "llm_model", "openai/gpt-oss-120b")

    calls = []

    class FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)
            self.headers = {}

        def raise_for_status(self):
            if self.status_code >= 400:
                import httpx
                raise httpx.HTTPStatusError("err", request=None, response=self)

        def json(self):
            return self._payload

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append((json["model"], len(json["messages"][1]["content"])))
        if len(calls) == 1:
            return FakeResp(
                400,
                {"error": {"message": "Please reduce the length of the messages or completion.", "code": "context_length_exceeded"}},
            )
        return FakeResp(200, {"choices": [{"message": {"content": '{"ok": true}'}}]})

    monkeypatch.setattr("app.llm_client.httpx.post", fake_post)
    out = llm_client.complete("sys", "x" * 9000)
    assert '"ok": true' in out
    assert len(calls) == 2
    assert calls[0][0] == "openai/gpt-oss-120b"
    assert calls[1][0] == "openai/gpt-oss-20b"
    assert "allam-2-7b" not in llm_client.GROQ_FALLBACK_MODELS


def test_groq_413_tpm_truncates_and_retries(monkeypatch):
    from app import llm_client

    monkeypatch.setattr(settings, "llm_provider", "groq")
    monkeypatch.setattr(settings, "llm_api_key", "gsk_test_key")
    monkeypatch.setattr(settings, "llm_model", "openai/gpt-oss-120b")

    calls = []

    class FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)
            self.headers = {}

        def raise_for_status(self):
            if self.status_code >= 400:
                import httpx
                raise httpx.HTTPStatusError("err", request=None, response=self)

        def json(self):
            return self._payload

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append((json["model"], len(json["messages"][1]["content"])))
        if len(calls) == 1:
            return FakeResp(413, {"error": {"message": "Request too large on TPM"}})
        return FakeResp(200, {"choices": [{"message": {"content": '{"ok": true}'}}]})

    monkeypatch.setattr("app.llm_client.httpx.post", fake_post)
    monkeypatch.setattr("app.llm_client.time.sleep", lambda s: None)
    out = llm_client.complete("sys", "y" * 5000)
    assert '"ok": true' in out
    assert len(calls) == 2
    assert calls[1][1] < 5000


def test_groq_tpd_10m35s_skips_exhausted_model_and_switches_to_20b(monkeypatch):
    from app import llm_client

    monkeypatch.setattr(settings, "llm_provider", "groq")
    monkeypatch.setattr(settings, "llm_api_key", "gsk_test_key")
    monkeypatch.setattr(settings, "llm_model", "openai/gpt-oss-120b")

    calls = []

    class FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)
            self.headers = {}

        def raise_for_status(self):
            if self.status_code >= 400:
                import httpx
                raise httpx.HTTPStatusError("err", request=None, response=self)

        def json(self):
            return self._payload

    def fake_post(url, headers=None, json=None, timeout=None):
        m = json["model"]
        calls.append(m)
        if m == "openai/gpt-oss-120b":
            return FakeResp(
                429,
                {
                    "error": {
                        "message": "Rate limit reached for model `openai/gpt-oss-120b` on tokens per day (TPD): Limit 200000, Used 199407. Please try again in 10m35.04s."
                    }
                },
            )
        return FakeResp(200, {"choices": [{"message": {"content": '{"ok": "20b"}'}}]})

    slept = []
    monkeypatch.setattr("app.llm_client.httpx.post", fake_post)
    monkeypatch.setattr("app.llm_client.time.sleep", lambda s: slept.append(s))

    out = llm_client.complete("sys", "usr")
    assert '"20b"' in out
    assert calls == ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
    assert slept == []


def test_fast_quality_audit_and_skip_llm_prompt_avoid_extra_llm_calls(tmp_path, monkeypatch):
    from app.agents.quality_control import quality_control

    monkeypatch.setattr(settings, "media_dir", str(tmp_path))
    monkeypatch.setattr(settings, "llm_api_key", "gsk_test_should_not_be_called")

    def forbid_llm(*args, **kwargs):
        raise AssertionError("Ne doit pas appeler le LLM quand skip_llm_prompt / fast_quality_audit est actif")

    monkeypatch.setattr("app.llm_client.complete", forbid_llm)

    vis = visual_generation({
        "tenant_id": "tenant_opt",
        "image_provider": "local",
        "skip_llm_prompt": True,
        "brand_profile": BRAND_PROFILE,
        "post_draft": {
            "platform": "instagram",
            "format": "image",
            "title": "Soin Eclat",
            "caption": "Formule naturelle au lotus et jojoba.",
            "cta": "Decouvrir",
            "hashtags": ["#Bio"],
            "visual_prompt_hint": "Botanical serum bottle on travertine stone, golden hour lighting, no text",
        },
    })
    assert vis["visual_asset"]["status"] == "ready"
    assert "Botanical serum bottle" in vis["visual_asset"]["prompt_used"]

    qc = quality_control({
        "brand_profile": BRAND_PROFILE,
        "post_draft": {
            "platform": "instagram",
            "format": "image",
            "title": "Soin Eclat",
            "caption": "Formule naturelle au lotus et jojoba.",
            "cta": "Decouvrir",
            "hashtags": ["#Bio"],
        },
        "visual_asset": vis["visual_asset"],
        "fast_quality_audit": True,
    })
    assert qc["decision"] == "accept"
    assert qc["quality_report"]["score"] >= 80


def test_groq_exhausted_falls_back_to_local_ollama(monkeypatch):
    from app import llm_client

    monkeypatch.setattr(settings, "llm_provider", "groq")
    monkeypatch.setattr(settings, "llm_api_key", "gsk_test_key")
    monkeypatch.setattr(settings, "llm_model", "openai/gpt-oss-120b")

    class FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)
            self.headers = {}

        def raise_for_status(self):
            if self.status_code >= 400:
                import httpx
                raise httpx.HTTPStatusError("err", request=None, response=self)

        def json(self):
            return self._payload

    def fake_get(url, timeout=3):
        return FakeResp(200, {"models": [{"name": "llama3.2:latest"}]})

    def fake_post(url, headers=None, json=None, timeout=None):
        if "api.groq.com" in url:
            return FakeResp(429, {"error": {"message": "Rate limit reached on tokens per day (TPD). Please try again in 15m."}})
        if "/api/chat" in url:
            assert json["model"] == "llama3.2:latest"
            return FakeResp(200, {"message": {"content": '{"ok": "ollama"}'}})
        raise AssertionError(f"Unexpected POST {url}")

    monkeypatch.setattr("app.llm_client.httpx.get", fake_get)
    monkeypatch.setattr("app.llm_client.httpx.post", fake_post)

    out = llm_client.complete("sys", "usr")
    assert '"ollama"' in out


def test_ask_json_rejects_schema_echo_and_recovers(monkeypatch):
    from app import llm_client
    from app.schemas import ContentPlan

    calls = []
    schema_echo = json.dumps({
        "$defs": {"ContentPlanItem": {"type": "object"}},
        "properties": {"campaign_summary": {"type": "string"}},
        "required": ["campaign_summary"],
        "type": "object",
    })
    valid_plan = json.dumps({
        "campaign_summary": "Plan semaine Facebook",
        "editorial_pillars": ["Decouverte"],
        "posting_cadence": "3/semaine",
        "start_date": "2026-12-08",
        "posts_per_week": 3,
        "weeks": 1,
        "items": [{"slot_index": 1, "platform": "facebook", "format": "image", "topic": "Lancement"}],
    })

    def fake_complete(system, user):
        calls.append(system)
        assert "$defs" not in system
        return schema_echo if len(calls) == 1 else valid_plan

    monkeypatch.setattr(llm_client, "complete", fake_complete)
    plan = llm_client.ask_json("Tu es Strategy.", "Fais un plan.", ContentPlan)
    assert plan.campaign_summary == "Plan semaine Facebook"
    assert len(calls) == 2
