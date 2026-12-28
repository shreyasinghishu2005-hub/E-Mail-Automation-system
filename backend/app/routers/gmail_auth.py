from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import OAuthCredential
from app.modules.email_reader import (
    create_gmail_auth_url,
    exchange_gmail_code,
    get_gmail_oauth_credentials,
)
from app.modules.pipeline import record_log


router = APIRouter(prefix="/api/gmail", tags=["Gmail OAuth2"])


@router.get("/status")
def gmail_status(db: Session = Depends(get_db)):
    settings = get_settings()
    cred = db.get(OAuthCredential, "gmail")
    client_id, client_secret = get_gmail_oauth_credentials(db)
    return {
        "connected": cred is not None,
        "account_email": cred.account_email if cred else None,
        "oauth_configured": bool(client_id and client_secret),
        "simulation_mode": settings.gmail_simulation_mode,
        "redirect_uri": settings.gmail_redirect_uri,
    }


@router.get("/auth-url")
def get_gmail_auth_url(db: Session = Depends(get_db)):
    try:
        url = create_gmail_auth_url(db=db)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"auth_url": url}


@router.get("/callback")
def gmail_oauth_callback(
    code: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if error:
        return RedirectResponse(url=f"{settings.frontend_url}?gmail_error={error}")
    if not code:
        raise HTTPException(status_code=400, detail="Missing OAuth authorization code.")

    try:
        account_email = exchange_gmail_code(db, code)
    except Exception as exc:
        record_log(
            db,
            module="email_reader",
            action="gmail_oauth_failed",
            status="error",
            message=f"Gmail OAuth callback failed: {exc}",
        )
        return RedirectResponse(url=f"{settings.frontend_url}?gmail_error=oauth_exchange_failed")

    record_log(
        db,
        module="email_reader",
        action="gmail_connected",
        message=f"Connected Gmail account: {account_email}",
    )
    return RedirectResponse(url=f"{settings.frontend_url}?gmail_connected=true")


@router.post("/disconnect")
def disconnect_gmail(db: Session = Depends(get_db)):
    cred = db.get(OAuthCredential, "gmail")
    if cred:
        db.delete(cred)
        db.commit()
        record_log(
            db,
            module="email_reader",
            action="gmail_disconnected",
            message="Disconnected Gmail OAuth credentials.",
        )
    return {"connected": False}
