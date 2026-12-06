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
