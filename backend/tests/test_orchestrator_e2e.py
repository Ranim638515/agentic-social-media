import json
import os

os.environ["DATABASE_URL"] = "sqlite:///./test.db"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.checkpointer import SQLAlchemyCheckpointer  # noqa: E402
from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.orchestrator import resume_workflow, start_workflow  # noqa: E402
from app.schemas import BrandProfile, ContentPlan, PostDraft, QualityReport, ResearchReport  # noqa: E402


def setup_module():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def teardown_module():
    Base.metadata.drop_all(bind=engine)


def _register(client: TestClient, company: str, email: str) -> dict:
    r = client.post(
        "/auth/register",
        json={"company_name": company, "email": email, "password": "motdepasse123"},
    )
    assert r.status_code == 201, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_orchestrator_boucle_qualite_et_hitl_persistant(monkeypatch, tmp_path):
    from app.config import settings
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))

    # Sequence : Agents 1, 2, 3, 4(v1), 6(v1), 7(revise), 4(v2), 6(v2), 7(accept), 10(learning)
    responses = iter([
        BrandProfile(
            brand_name="BioLab",
            sector="Cosmetiques",
            tone="Authentique",
            languages=["fr"],
            visual_identity={"colors": ["#2D6A4F"], "style": "Epure"},
            forbidden_claims=["guerison garantie"],
        ).model_dump(),
        ResearchReport(trending_keywords_and_topics=["bio", "hydratation"]).model_dump(),
        ContentPlan(
            campaign_summary="Lancement serum",
            editorial_pillars=["Education"],
            posting_cadence="3/sem",
            start_date="2026-12-07",
            posts_per_week=3,
            weeks=1,
            items=[
                {
                    "slot_index": 1,
                    "scheduled_date": "2026-12-07",
                    "platform": "instagram",
                    "format": "image",
                    "pillar": "Education",
                    "topic": "Hydratation",
                    "objective": "engagement",
                    "angle": "Naturel",
                }
            ],
        ).model_dump(),
        # Tour 1 (contient un texte a corriger)
        PostDraft(
            platform="instagram",
            title="Serum Bio",
            caption="Brouillon initial.",
            cta="Achetez",
            hashtags=["Bio"],
        ).model_dump(),
        PostDraft(
            platform="instagram",
            title="Serum Bio",
            caption="Brouillon optimise.",
            cta="Lien en bio",
            hashtags=["#Bio", "#Soin"],
        ).model_dump(),
        QualityReport(
            score=58,
            issues=[{"category": "tone", "severity": "medium", "message": "Ajouter un hook", "target": "content"}],
            revision_instructions="Ajouter une accroche plus engageante",
            revision_target="content",
            decision="revise",
        ).model_dump(),
        # Tour 2 apres correction
        PostDraft(
            platform="instagram",
            title="Serum Bio Eclat",
            caption="Votre peau merite le meilleur des actifs naturels.",
            cta="Lien en bio",
            hashtags=["#Bio"],
        ).model_dump(),
        PostDraft(
            platform="instagram",
            title="Serum Bio Eclat",
            caption="Votre peau merite le meilleur des actifs naturels.",
            cta="Enregistrez et cliquez sur le lien en bio !",
            hashtags=["#Bio", "#Hydratation", "#CleanBeauty"],
        ).model_dump(),
        QualityReport(score=93, decision="accept", revision_target="none").model_dump(),
        # Learning
        {
            "top_performing_formats": ["image"],
            "top_performing_pillars": ["Education"],
            "recommendations": [],
            "memory_summary": "Bon engagement initial.",
        },
    ])
    monkeypatch.setattr("app.agents.research.search_web", lambda q, max_results=4: [])
    monkeypatch.setattr("app.llm_client.complete", lambda s, u: json.dumps(next(responses)))

    thread_id = "test-hitl-thread-1"
    SessionTesting = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    saver = SQLAlchemyCheckpointer(session_factory=SessionTesting)

    res1 = start_workflow(
        thread_id=thread_id,
        initial_state={
            "campaign_goal": "Lancer notre serum bio",
            "business_description": "BioLab fabrique des soins bio.",
            "target_platforms": ["instagram"],
            "execute_now": True,
        },
        checkpointer=saver,
        session_factory=SessionTesting,
    )
    assert res1["interrupted"] is True
    assert res1["next_nodes"] == ["human_approval"]
    assert res1["state"]["revision_count"] == 1
    assert res1["state"]["decision"] == "accept"

    # Reprise via un nouvel objet Checkpointer (prouve la persistance SQLite/PostgreSQL)
    saver2 = SQLAlchemyCheckpointer(session_factory=SessionTesting)
    res2 = resume_workflow(
        thread_id=thread_id,
        resume_payload={"decision": "approve", "approved_version": 1},
        checkpointer=saver2,
        session_factory=SessionTesting,
    )
    assert res2["interrupted"] is False
    assert res2["state"]["approval_status"] == "approved"
    assert res2["state"]["publication_results"]["results"][0]["status"] == "published"
    assert res2["state"]["analytics_report"]["total_reach"] > 0
    assert len(res2["state"]["brand_memory"]) == 1


def test_api_e2e_workflow_invalidation_approbation_et_isolation(monkeypatch, tmp_path):
    from app.config import settings
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))

    with TestClient(app) as client:
        hdr_a = _register(client, "Atelier A", "admin@ateliera.com")
        hdr_b = _register(client, "Atelier B", "admin@atelierb.com")

        # 1. Connecter un compte social (le token chiffre ne doit JAMAIS etre expose)
        acc = client.post(
            "/social-accounts",
            json={
                "platform": "instagram",
                "account_name": "@atelier_a",
                "external_id": "ig_12345",
                "access_token": "test_secret_token",
            },
            headers=hdr_a,
        )
        assert acc.status_code == 201
        assert "encrypted_token" not in acc.json()
        assert "access_token" not in acc.json()
        assert acc.json()["has_token"] is True

        # 2. Creer une campagne et lancer le workflow en mode demo (sans cle LLM)
        camp = client.post(
            "/campaigns",
            json={"name": "Campagne Ete", "goal": "Promouvoir notre serum eclat"},
            headers=hdr_a,
        )
        assert camp.status_code == 201
        cid = camp.json()["id"]

        run = client.post(
            f"/workflows/campaigns/{cid}/run",
            json={"business_description": "Atelier A cree des soins naturels.", "platform": "instagram", "demo_mode": True},
            headers=hdr_a,
        )
        assert run.status_code == 200, run.text
        run_data = run.json()
        assert run_data["interrupted"] is True
        post_id = run_data["post"]["id"]
        assert run_data["post"]["status"] == "in_review"
        assert run_data["post"]["version"] == 1
        assert len(run_data["post"]["media"]) == 1

        # 3. Isolation multi-tenant : Atelier B ne peut ni voir ni approuver le post de A
        assert client.get(f"/posts/{post_id}", headers=hdr_b).status_code == 404
        assert client.post(
            f"/approvals/posts/{post_id}/decide",
            json={"decision": "approve"},
            headers=hdr_b,
        ).status_code == 404

        # 4. Sans approbation, la publication doit etre bloquee
        blocked = client.post(f"/workflows/posts/{post_id}/publish", json={}, headers=hdr_a)
        assert blocked.status_code == 400

        # 5. Approbation humaine -> v1 approuvee
        ok_app = client.post(
            f"/approvals/posts/{post_id}/decide",
            json={"decision": "approve", "comment": "Parfait"},
            headers=hdr_a,
        )
        assert ok_app.status_code == 200
        assert ok_app.json()["status"] == "approved"

        # 6. SECURITE : modification apres approbation invalide l'approbation precedente !
        edited = client.put(
            f"/posts/{post_id}",
            json={"title": "Titre modifie apres coup"},
            headers=hdr_a,
        )
        assert edited.status_code == 200
        assert edited.json()["version"] == 2
        assert edited.json()["status"] == "in_review"

        blocked_after_edit = client.post(f"/workflows/posts/{post_id}/publish", json={}, headers=hdr_a)
        assert blocked_after_edit.status_code == 400

        # 7. Re-approbation de la v2 puis publication + analytics + learning
        re_app = client.post(
            f"/approvals/posts/{post_id}/decide",
            json={"decision": "approve"},
            headers=hdr_a,
        )
        assert re_app.status_code == 200 and re_app.json()["version"] == 2

        pub = client.post(f"/workflows/posts/{post_id}/publish", json={}, headers=hdr_a)
        assert pub.status_code == 200, pub.text
        pub_data = pub.json()
        assert pub_data["post"]["status"] == "published"
        assert pub_data["publication_results"]["results"][0]["status"] == "published"
        assert pub_data["analytics_report"]["total_reach"] > 0

        summary = client.get("/workflows/analytics/summary", headers=hdr_a)
        assert summary.status_code == 200
        assert summary.json()["published_count"] == 1
        assert len(summary.json()["memories"]) >= 1


def test_weekly_plan_mix_calendar_reschedule_and_auto_publish_facebook(monkeypatch, tmp_path):
    from datetime import datetime, timedelta, timezone
    from app.config import settings

    monkeypatch.setattr(settings, "media_dir", str(tmp_path))

    with TestClient(app) as client:
        hdr = _register(client, "Maison Botanique", "owner@maisonbotanique.com")

        camp = client.post(
            "/campaigns",
            json={"name": "Semaine Lancement FB", "goal": "Lancer nos soins botaniques sur Facebook"},
            headers=hdr,
        )
        assert camp.status_code == 201
        cid = camp.json()["id"]

        # 1. Plan complet de 3 posts sur la semaine : 2 images + 1 video sur Facebook
        run = client.post(
            f"/workflows/campaigns/{cid}/run",
            json={
                "business_description": "Maison Botanique cree des soins bio a Tunis.",
                "platform": "facebook",
                "image_provider": "local",
                "start_date": "2026-12-07",
                "image_count": 2,
                "video_count": 1,
                "carousel_count": 0,
                "demo_mode": True,
            },
            headers=hdr,
        )
        assert run.status_code == 200, run.text
        data = run.json()
        posts = data["posts"]
        assert len(posts) == 3
        assert sum(1 for p in posts if p["format"] == "image") == 2
        assert sum(1 for p in posts if p["format"] == "video") == 1
        assert all(p["platform"] == "facebook" for p in posts)
        assert all(p["scheduled_at"] is not None for p in posts)
        assert len({p["scheduled_at"][:10] for p in posts}) == 3
        assert len(data["content_plan"]["items"]) == 3

        # 2. Approuver & programmer 2 posts : un arrive a echeance (passe) et un futur
        past_dt = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
        future_dt = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()

        due_post_id = posts[0]["id"]
        future_post_id = posts[1]["id"]

        sched_due = client.post(
            f"/approvals/posts/{due_post_id}/decide",
            json={"decision": "approve", "schedule": True, "scheduled_at": past_dt},
            headers=hdr,
        )
        assert sched_due.status_code == 200, sched_due.text
        assert sched_due.json()["status"] == "scheduled"
        assert sched_due.json()["version"] == 1

        sched_future = client.post(
            f"/approvals/posts/{future_post_id}/decide",
            json={"decision": "approve", "schedule": True, "scheduled_at": future_dt},
            headers=hdr,
        )
        assert sched_future.status_code == 200
        assert sched_future.json()["status"] == "scheduled"

        # 3. Changer uniquement la date dans le calendrier ne casse pas le statut programme
        new_future_dt = (datetime.now(timezone.utc) + timedelta(days=4)).isoformat()
        re_date = client.put(
            f"/posts/{future_post_id}",
            json={"scheduled_at": new_future_dt},
            headers=hdr,
        )
        assert re_date.status_code == 200
        assert re_date.json()["status"] == "scheduled"
        assert re_date.json()["version"] == 1

        # 4. Le planificateur publie automatiquement uniquement le post echu sur Facebook
        due_run = client.post("/workflows/scheduler/run-due", headers=hdr)
        assert due_run.status_code == 200, due_run.text
        due_res = due_run.json()
        assert due_res["published_count"] == 1
        assert due_res["published"][0]["post_id"] == due_post_id
        assert due_res["published"][0]["platform"] == "facebook"
        assert due_res["published"][0]["status"] == "published"

        p_due_after = client.get(f"/posts/{due_post_id}", headers=hdr).json()
        p_fut_after = client.get(f"/posts/{future_post_id}", headers=hdr).json()
        assert p_due_after["status"] == "published"
        assert p_fut_after["status"] == "scheduled"


def test_bulk_approve_schedule_and_multiplatform_generation(monkeypatch, tmp_path):
    from datetime import datetime, timedelta, timezone
    from app.config import settings

    monkeypatch.setattr(settings, "media_dir", str(tmp_path))

    with TestClient(app) as client:
        hdr = _register(client, "Terra Spa", "contact@terraspa.com")
        camp = client.post(
            "/campaigns",
            json={"name": "Semaine Dual Plateformes", "goal": "Offre spa detente Facebook et Instagram"},
            headers=hdr,
        )
        assert camp.status_code == 201
        cid = camp.json()["id"]

        run = client.post(
            f"/workflows/campaigns/{cid}/run",
            json={
                "business_description": "Terra Spa propose massages et soins thermaux.",
                "platform": "facebook",
                "platforms": ["facebook", "instagram"],
                "image_provider": "local",
                "start_date": "2026-12-07",
                "image_count": 2,
                "video_count": 1,
                "demo_mode": True,
            },
            headers=hdr,
        )
        assert run.status_code == 200, run.text
        posts = run.json()["posts"]
        assert len(posts) == 6
        assert sum(1 for p in posts if p["platform"] == "facebook") == 3
        assert sum(1 for p in posts if p["platform"] == "instagram") == 3

        past_iso = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
        schedules = {p["id"]: past_iso for p in posts}
        bulk = client.post(
            f"/approvals/campaigns/{cid}/approve-schedule-all",
            json={"comment": "Tout valider ensemble", "schedules": schedules},
            headers=hdr,
        )
        assert bulk.status_code == 200, bulk.text
        assert len(bulk.json()) == 6
        assert all(p["status"] == "scheduled" for p in bulk.json())

        due_res = client.post("/workflows/scheduler/run-due", headers=hdr)
        assert due_res.status_code == 200
        assert due_res.json()["published_count"] == 6


def test_real_facebook_page_discovery_connect_verify_and_local_upload(monkeypatch, tmp_path):
    from pathlib import Path
    from app.config import settings
    from app.tools import meta_api

    monkeypatch.setattr(settings, "meta_mock_mode", False)
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))

    sample_png = tmp_path / "sample_fb.png"
    sample_png.write_bytes(b"\x89PNG\r\n\x1a\nfake_png_bytes")

    class FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)

        def json(self):
            return self._payload

    def fake_get(url, params=None, timeout=20):
        if url.endswith("/me/accounts"):
            return FakeResp(
                200,
                {
                    "data": [
                        {
                            "id": "9988776655",
                            "name": "Atelier Naturel Officiel",
                            "category": "Health/Beauty",
                            "access_token": "EAA_REAL_PAGE_TOKEN_XYZ",
                            "instagram_business_account": {"id": "1784140011", "username": "atelier_naturel"},
                        }
                    ]
                },
            )
        if url.endswith("/me/permissions"):
            return FakeResp(
                200,
                {
                    "data": [
                        {"permission": "pages_manage_posts", "status": "granted"},
                        {"permission": "pages_read_engagement", "status": "granted"},
                    ]
                },
            )
        return FakeResp(200, {"id": "9988776655", "name": "Atelier Naturel Officiel"})

    captured_upload = {}

    def fake_post(url, data=None, files=None, timeout=60):
        captured_upload["url"] = url
        captured_upload["data"] = data or {}
        captured_upload["has_file"] = bool(files and "source" in files)
        return FakeResp(200, {"post_id": "9988776655_112233"})

    monkeypatch.setattr(meta_api.httpx, "get", fake_get)
    monkeypatch.setattr(meta_api.httpx, "post", fake_post)

    with TestClient(app) as client:
        hdr = _register(client, "Atelier FB Reel", "fb@atelier.com")

        disc = client.post(
            "/social-accounts/discover-pages",
            json={"access_token": "EAA_USER_TOKEN_ABC123"},
            headers=hdr,
        )
        assert disc.status_code == 200, disc.text
        assert disc.json()[0]["page_id"] == "9988776655"
        assert disc.json()[0]["instagram_username"] == "atelier_naturel"

        conn = client.post(
            "/social-accounts/connect-by-token",
            json={
                "access_token": "EAA_USER_TOKEN_ABC123",
                "page_id": "9988776655",
                "connect_instagram": True,
            },
            headers=hdr,
        )
        assert conn.status_code == 201, conn.text
        saved = conn.json()
        assert len(saved) == 2
        fb_acc = [a for a in saved if a["platform"] == "facebook"][0]

        ver = client.post(f"/social-accounts/{fb_acc['id']}/verify", headers=hdr)
        assert ver.status_code == 200, ver.text
        assert ver.json()["sandbox"] is False
        assert ver.json()["name"] == "Atelier Naturel Officiel"

    # Verifie que publish_to_facebook upload bien une image locale en multipart
    out = meta_api.publish_to_facebook(
        page_id="9988776655",
        access_token="EAA_REAL_PAGE_TOKEN_XYZ",
        message="Nouveau serum bio disponible !",
        image_url="/media/sample_fb.png",
        media_type="image",
    )
    assert out["sandbox"] is False
    assert out["id"] == "9988776655_112233"
    assert captured_upload["url"].endswith("/9988776655/photos")
    assert captured_upload["has_file"] is True


def test_upload_custom_mp4_and_publish_video_to_facebook(monkeypatch, tmp_path):
    from app.config import settings
    from app.tools import meta_api

    monkeypatch.setattr(settings, "meta_mock_mode", False)
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))

    class FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)

        def json(self):
            return self._payload

    captured = {}

    def fake_post(url, data=None, files=None, **kwargs):
        if "facebook.com" in url:
            captured["url"] = url
            captured["has_file"] = bool(files and "source" in files)
            return FakeResp(200, {"id": "fb_vid_999888"})
        return FakeResp(200, {"results": []})

    monkeypatch.setattr("app.agents.research.search_web", lambda q, max_results=4: [])
    monkeypatch.setattr(meta_api.httpx, "post", fake_post)

    with TestClient(app) as client:
        hdr = _register(client, "Atelier Video FB", "vid@atelier.com")
        client.post(
            "/social-accounts",
            json={
                "platform": "facebook",
                "account_name": "Atelier Video Page",
                "external_id": "5544332211",
                "access_token": "EAA_REAL_VIDEO_TOKEN",
            },
            headers=hdr,
        )
        camp = client.post("/campaigns", json={"name": "Campagne Video", "goal": "Demo produit MP4"}, headers=hdr)
        cid = camp.json()["id"]
        run = client.post(
            f"/workflows/campaigns/{cid}/run",
            json={
                "business_description": "Atelier Video vend des soins bio.",
                "platform": "instagram",
                "image_provider": "local",
                "demo_mode": True,
            },
            headers=hdr,
        )
        assert run.status_code == 200, run.text
        post_id = run.json()["post"]["id"]

        up = client.post(
            f"/posts/{post_id}/media",
            files={"file": ("promo.mp4", b"\x00\x00\x00\x20ftypisom_fake_mp4", "video/mp4")},
            headers=hdr,
        )
        assert up.status_code == 200, up.text
        up_data = up.json()
        assert up_data["format"] == "video"
        assert up_data["media"][0]["media_type"] == "video"
        assert up_data["media"][0]["file_path"].endswith(".mp4")

        app_res = client.post(f"/approvals/posts/{post_id}/decide", json={"decision": "approve"}, headers=hdr)
        assert app_res.status_code == 200

        pub = client.post(
            f"/workflows/posts/{post_id}/publish",
            json={"target_platforms": ["facebook"], "execute_now": True},
            headers=hdr,
        )
        assert pub.status_code == 200, pub.text
        assert pub.json()["post"]["status"] == "published"
        assert "graph-video.facebook.com" in captured["url"]
        assert captured["url"].endswith("/5544332211/videos")
        assert captured["has_file"] is True
