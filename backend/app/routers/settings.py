from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import AutomationRule, AutomationSetting
from app.modules.pipeline import get_runtime_settings, record_log
from app.schemas import AutomationRuleCreate, AutomationRuleRead, SettingsUpdateRequest


router = APIRouter(prefix="/api/settings", tags=["Settings & Rules"])


@router.get("")
def get_all_settings(db: Session = Depends(get_db)):
    env = get_settings()
    runtime_cfg = get_runtime_settings(db)
    rules = db.query(AutomationRule).order_by(AutomationRule.id.asc()).all()
    return {
        **runtime_cfg,
        "providers_configured": {
            "gemini": bool(env.gemini_api_key),
            "openai": bool(env.openai_api_key),
        },
        "gmail_oauth_configured": env.gmail_oauth_configured,
        "gmail_simulation_mode": env.gmail_simulation_mode,
        "rules": [AutomationRuleRead.model_validate(r).model_dump() for r in rules],
    }


def _upsert_setting(db: Session, key: str, value) -> None:
    row = db.get(AutomationSetting, key)
    if row:
        row.value = value
    else:
        db.add(AutomationSetting(key=key, value=value))


@router.put("")
def update_settings(payload: SettingsUpdateRequest, db: Session = Depends(get_db)):
    if payload.default_ai_provider is not None:
        _upsert_setting(db, "default_ai_provider", payload.default_ai_provider)
    if payload.gemini_model is not None:
        _upsert_setting(db, "gemini_model", payload.gemini_model)
    if payload.openai_model is not None:
        _upsert_setting(db, "openai_model", payload.openai_model)
    if payload.category_personas is not None:
        _upsert_setting(db, "category_personas", payload.category_personas)
    if payload.vip_domains_and_senders is not None:
        _upsert_setting(db, "vip_domains_and_senders", payload.vip_domains_and_senders)
    if payload.followup_default_hours is not None:
        _upsert_setting(db, "followup_default_hours", payload.followup_default_hours)

    db.commit()
    record_log(
        db,
        module="system",
        action="settings_updated",
        details=payload.model_dump(exclude_none=True),
        message="Updated AI provider and automation settings.",
    )
    return get_all_settings(db)


@router.get("/rules", response_model=list[AutomationRuleRead])
def list_rules(db: Session = Depends(get_db)):
    return db.query(AutomationRule).order_by(AutomationRule.id.asc()).all()


@router.post("/rules", response_model=AutomationRuleRead)
def create_rule(payload: AutomationRuleCreate, db: Session = Depends(get_db)):
    # Enforce mandatory manual approval policy
    rule = AutomationRule(
        name=payload.name,
        category=payload.category,
        match_sender_pattern=payload.match_sender_pattern,
        match_subject_keywords=payload.match_subject_keywords,
        target_priority=payload.target_priority,
        requires_manual_approval=True,
        auto_schedule_followup_hours=payload.auto_schedule_followup_hours,
        custom_reply_instruction=payload.custom_reply_instruction,
        enabled=payload.enabled,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.patch("/rules/{rule_id}/toggle", response_model=AutomationRuleRead)
def toggle_rule(rule_id: int, db: Session = Depends(get_db)):
    rule = db.get(AutomationRule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found.")
    rule.enabled = not rule.enabled
    db.commit()
    db.refresh(rule)
    return rule


@router.delete("/rules/{rule_id}")
def delete_rule(rule_id: int, db: Session = Depends(get_db)):
    rule = db.get(AutomationRule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found.")
    db.delete(rule)
    db.commit()
    return {"deleted": True, "rule_id": rule_id}
