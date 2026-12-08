import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app import models  # noqa: F401  (enregistre les tables)
from app.config import settings
from app.database import Base, engine
from app.routers import (
    approvals,
    auth,
    brands,
    campaigns,
    notifications,
    posts,
    social_accounts,
    workflows,
)
from app.scheduler import publish_due_scheduled_posts


async def _scheduled_publisher_loop():
    """Verifie toutes les 20s les posts approuves dont scheduled_at <= maintenant."""
    while True:
        await asyncio.sleep(20)
        try:
            await asyncio.to_thread(publish_due_scheduled_posts)
        except asyncio.CancelledError:
            raise
        except Exception:
            pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    Path(settings.media_dir).mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    scheduler_task = asyncio.create_task(_scheduled_publisher_loop())
    try:
        yield
    finally:
        scheduler_task.cancel()
        await asyncio.gather(scheduler_task, return_exceptions=True)


app = FastAPI(title="Agentic AI Social Media", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Path(settings.media_dir).mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")

app.include_router(auth.router)
app.include_router(brands.router)
app.include_router(social_accounts.router)
app.include_router(campaigns.router)
app.include_router(posts.router)
app.include_router(approvals.router)
app.include_router(workflows.router)
app.include_router(notifications.router)


@app.get("/health")
def health():
    return {"status": "ok"}
