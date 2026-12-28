from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.routers import analytics, drafts, emails, followups, gmail_auth, n8n_webhooks, settings
from app.seed import seed_defaults, seed_demo_emails


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_defaults(db)
        if os.getenv("MAIL_AUTOMATION_SKIP_DEMO_SEED") != "1":
            seed_demo_emails(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    cfg = get_settings()
    app = FastAPI(
        title=cfg.app_name,
        version="1.0.0",
        description=(
            "All-in-One Mail Automation System (Personal, Hacker's Unity, Business/Sponsorship) "
            "with configurable Gemini & OpenAI drafting and mandatory manual approval."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(emails.router)
    app.include_router(drafts.router)
    app.include_router(followups.router)
    app.include_router(analytics.router)
    app.include_router(settings.router)
    app.include_router(gmail_auth.router)
    app.include_router(n8n_webhooks.router)

    @app.get("/health", tags=["Health"])
    def healthcheck():
        return {"status": "ok", "app": cfg.app_name, "automation_level": cfg.automation_level}

    return app


app = create_app()
