from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.reporting import get_analytics_overview, query_logs
from app.schemas import AnalyticsOverview, AutomationLogRead


router = APIRouter(prefix="/api/analytics", tags=["Tracking & Reporting"])


@router.get("/overview", response_model=AnalyticsOverview)
def analytics_overview(db: Session = Depends(get_db)):
    return get_analytics_overview(db)


@router.get("/logs", response_model=list[AutomationLogRead])
def analytics_logs(
    module: str | None = Query(default=None),
    status: str | None = Query(default=None),
    email_id: int | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    return query_logs(db, module=module, status=status, email_id=email_id, limit=limit)
