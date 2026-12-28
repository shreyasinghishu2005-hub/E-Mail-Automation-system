from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import AutomationSetting, OAuthCredential
from app.modules.email_reader import (
    IMAP_PRESETS,
    fetch_recent_connected_messages,
    get_gmail_oauth_credentials,
    get_imap_smtp_config,
    save_imap_smtp_connector,
    test_imap_smtp_connection,
)
from app.modules.pipeline import process_incoming_email, record_log
from app.schemas import GmailOAuthConfigRequest, ImapConnectorRequest


router = APIRouter(prefix="/api/connectors", tags=["Mail Connectors"])


@router.get("/status")
def connector_status(db: Session = Depends(get_db)):
    settings = get_settings()
    gmail_cred = db.get(OAuthCredential, "gmail")
    imap_cfg = get_imap_smtp_config(db)
    client_id, client_secret = get_gmail_oauth_credentials(db)

    active_type = None
    account_email = None
    if gmail_cred is not None:
        active_type = "gmail_oauth"
        account_email = gmail_cred.account_email
    elif imap_cfg is not None:
        active_type = "imap_smtp"
        account_email = imap_cfg.get("email")

    return {
        "connected": active_type is not None,
        "active_type": active_type,
        "account_email": account_email,
        "simulation_mode": settings.gmail_simulation_mode,
        "presets": IMAP_PRESETS,
        "gmail_oauth": {
            "connected": gmail_cred is not None,
            "account_email": gmail_cred.account_email if gmail_cred else None,
            "oauth_configured": bool(client_id and client_secret),
            "client_id_preview": f"{client_id[:14]}..." if client_id else None,
            "redirect_uri": settings.gmail_redirect_uri,
        },
        "imap_smtp": {
            "connected": imap_cfg is not None,
            "account_email": imap_cfg.get("email") if imap_cfg else None,
            "preset": imap_cfg.get("preset") if imap_cfg else None,
            "imap_host": imap_cfg.get("imap_host") if imap_cfg else None,
            "imap_port": imap_cfg.get("imap_port") if imap_cfg else None,
            "smtp_host": imap_cfg.get("smtp_host") if imap_cfg else None,
            "smtp_port": imap_cfg.get("smtp_port") if imap_cfg else None,
        },
    }


@router.post("/imap/test")
def test_imap_connector(payload: ImapConnectorRequest):
    try:
        info = test_imap_smtp_connection(
            email_address=payload.email,
            password=payload.password,
            preset=payload.preset,
            imap_host=payload.imap_host,
            imap_port=payload.imap_port,
            smtp_host=payload.smtp_host,
            smtp_port=payload.smtp_port,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return info


@router.post("/imap/connect")
def connect_imap_connector(payload: ImapConnectorRequest, db: Session = Depends(get_db)):
    try:
        info = test_imap_smtp_connection(
            email_address=payload.email,
            password=payload.password,
            preset=payload.preset,
            imap_host=payload.imap_host,
            imap_port=payload.imap_port,
            smtp_host=payload.smtp_host,
            smtp_port=payload.smtp_port,
        )
        saved = save_imap_smtp_connector(
            db,
            email_address=payload.email,
            password=payload.password,
            preset=payload.preset,
            imap_host=payload.imap_host,
            imap_port=payload.imap_port,
            smtp_host=payload.smtp_host,
            smtp_port=payload.smtp_port,
        )
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    record_log(
        db,
        module="email_reader",
        action="imap_connector_connected",
        details={"preset": saved["preset"], "imap_host": saved["imap_host"]},
        message=f"Connected IMAP/SMTP mailbox: {saved['email']}",
    )
    return {
        "connected": True,
        "account_email": saved["email"],
        "inbox_messages": info.get("inbox_messages", 0),
        "preset": saved["preset"],
        "imap_host": saved["imap_host"],
        "smtp_host": saved["smtp_host"],
    }


@router.post("/imap/disconnect")
def disconnect_imap_connector(db: Session = Depends(get_db)):
    row = db.get(OAuthCredential, "imap_smtp")
    if row:
        db.delete(row)
        db.commit()
        record_log(
            db,
            module="email_reader",
            action="imap_connector_disconnected",
            message="Disconnected IMAP/SMTP mail connector.",
        )
    return {"connected": False}


@router.post("/gmail-oauth/config")
def save_gmail_oauth_client_config(payload: GmailOAuthConfigRequest, db: Session = Depends(get_db)):
    client_id = payload.client_id.strip()
    client_secret = payload.client_secret.strip()
    if not client_id or not client_secret:
        raise HTTPException(status_code=400, detail="Both Client ID and Client Secret are required.")

    value = {"client_id": client_id, "client_secret": client_secret}
    row = db.get(AutomationSetting, "gmail_oauth_client")
    if row:
        row.value = value
    else:
        db.add(
            AutomationSetting(
                key="gmail_oauth_client",
                value=value,
                description="Google Cloud OAuth2 Web Client credentials configured via UI",
            )
        )
    db.commit()
    record_log(
        db,
        module="system",
        action="gmail_oauth_client_saved",
        message="Saved Google OAuth2 Client credentials for Gmail connector.",
    )
    return {"configured": True, "client_id_preview": f"{client_id[:14]}..."}


@router.post("/sync")
def sync_connected_mailbox(
    max_results: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    try:
        connector_type, messages = fetch_recent_connected_messages(db, max_results=max_results)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        record_log(
            db,
            module="email_reader",
            action="mailbox_sync_failed",
            status="error",
            message=f"Mailbox sync failed: {exc}",
        )
        raise HTTPException(status_code=502, detail=f"Mail connector sync error: {exc}") from exc

    ingested_ids: list[int] = []
    skipped_duplicates = 0
    for msg in messages:
        em, created = process_incoming_email(db, msg)
        if created:
            ingested_ids.append(em.id)
        else:
            skipped_duplicates += 1

    record_log(
        db,
        module="email_reader",
        action="mailbox_synced",
        details={"connector_type": connector_type, "new_emails": len(ingested_ids)},
        message=f"Synced {len(ingested_ids)} new email(s) via {connector_type}.",
    )
    return {
        "connector_type": connector_type,
        "fetched": len(messages),
        "new_emails": len(ingested_ids),
        "skipped_duplicates": skipped_duplicates,
        "ingested_email_ids": ingested_ids,
    }
