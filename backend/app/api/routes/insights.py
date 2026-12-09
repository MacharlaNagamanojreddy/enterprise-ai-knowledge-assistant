from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import DbSession, InsightsViewer, UserAdmin
from app.schemas.audit import AuditEventRead, AuditPage
from app.schemas.insights import Insights
from app.services.audit_service import AuditService
from app.services.insights_service import InsightsService

router = APIRouter(tags=["insights & audit"])


@router.get("/insights", response_model=Insights)
def get_insights(_: InsightsViewer, db: DbSession, days: Annotated[int, Query(ge=1, le=365)] = 30):
    """Answer analytics and knowledge gaps (anonymised). Manager or Admin."""
    return InsightsService(db).compute(days)


@router.get("/admin/audit", response_model=AuditPage)
def get_audit_log(
    _: UserAdmin,
    db: DbSession,
    action: str | None = None,
    actor: Annotated[str | None, Query(description="Filter by actor email (contains)")] = None,
    before: Annotated[datetime | None, Query(description="Cursor from next_before")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
):
    """The audit trail, newest first, with cursor pagination. Admin only."""
    svc = AuditService(db)
    events = svc.query(action=action, actor_email=actor, before=before, limit=limit)
    return AuditPage(
        events=[AuditEventRead.model_validate(e) for e in events],
        actions=svc.actions(),
        next_before=events[-1].created_at if len(events) == limit else None,
    )
