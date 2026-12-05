import os

os.environ["DATABASE_URL"] = "sqlite:///./test.db"

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


def setup_module():
    Base.metadata.drop_all(bind=engine)


def teardown_module():
    Base.metadata.drop_all(bind=engine)


def register(c, company, email):
    r = c.post("/auth/register", json={"company_name": company, "email": email, "password": "motdepasse123"})
    assert r.status_code == 201, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_isolation_entre_entreprises():
    with TestClient(app) as c:
        a = register(c, "Cosmetix", "a@cosmetix.com")
        b = register(c, "Pizzeria", "b@pizzeria.com")

        r = c.post("/campaigns", json={"name": "Nouvelle gamme", "goal": "Visibilite"}, headers=a)
        assert r.status_code == 201
        cid = r.json()["id"]

        assert len(c.get("/campaigns", headers=a).json()) == 1       # A voit sa campagne
        assert c.get("/campaigns", headers=b).json() == []           # B ne voit rien
        assert c.get(f"/campaigns/{cid}", headers=a).status_code == 200
        assert c.get(f"/campaigns/{cid}", headers=b).status_code == 404  # acces croise refuse


def test_login_et_acces_protege():
    with TestClient(app) as c:
        register(c, "Boutique", "x@boutique.com")
        assert c.get("/campaigns").status_code == 401               # sans token
        ok = c.post("/auth/login", data={"username": "x@boutique.com", "password": "motdepasse123"})
        assert ok.status_code == 200
        bad = c.post("/auth/login", data={"username": "x@boutique.com", "password": "mauvais"})
        assert bad.status_code == 401
        me = c.get("/auth/me", headers={"Authorization": "Bearer " + ok.json()["access_token"]})
        assert me.json()["role"] == "admin"
        dup = c.post("/auth/register", json={"company_name": "Autre", "email": "x@boutique.com", "password": "motdepasse123"})
        assert dup.status_code == 409
