from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import models  # noqa: F401  (enregistre les tables)
from app.database import Base, engine
from app.routers import auth, campaigns


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)  # simple pour demarrer ; Alembic plus tard
    yield


app = FastAPI(title="Agentic AI Social Media", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(campaigns.router)


@app.get("/health")
def health():
    return {"status": "ok"}
