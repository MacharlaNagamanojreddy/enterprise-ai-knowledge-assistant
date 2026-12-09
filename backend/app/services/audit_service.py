"""Audit trail: record who did what, and let admins browse it."""

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit import AuditEvent
from app.models.user import User


def record(
    db: Session,
    actor: User | None,
    action: str,
    summary: str,
    *,
    target_type: str | None = None,
    target_id: object | None = None,
    actor_email: str | None = None,
    **details: Any,
) -> None:
    """Append an audit event and commit it.

    Called after the audited action succeeded, so a failed action leaves no misleading
    trail. Values in `details` must be JSON-serialisable.
    """
    db.add(
        AuditEvent(
            actor_id=actor.id if actor else None,
            actor_email=actor.email if actor else actor_email,
            action=action,
            target_type=target_type,
            target_id=str(target_id) if target_id is not None else None,
            summary=summary,
            details={k: v for k, v in details.items() if v is not None},
        )
    )
    db.commit()


class AuditService:
    def __init__(self, db: Session):
        self.db = db

    def query(
        self,
        *,
        action: str | None = None,
        actor_email: str | None = None,
        before: datetime | None = None,
        limit: int = 50,
    ) -> list[AuditEvent]:
        stmt = select(AuditEvent)
        if action:
            stmt = stmt.where(AuditEvent.action == action)
        if actor_email:
            stmt = stmt.where(AuditEvent.actor_email.ilike(f"%{actor_email}%"))
        if before:
            stmt = stmt.where(AuditEvent.created_at < before)
        stmt = stmt.order_by(AuditEvent.created_at.desc(), AuditEvent.id).limit(limit)
        return list(self.db.scalars(stmt))

    def actions(self) -> list[str]:
        return list(
            self.db.scalars(select(AuditEvent.action).distinct().order_by(AuditEvent.action))
        )


ACTIONS = {
    "auth.login": "Signed in",
    "auth.login_failed": "Failed sign-in",
    "auth.login_throttled": "Sign-in throttled",
    "auth.register": "Registered",
    "kb.create": "Created knowledge base",
    "kb.update": "Updated knowledge base",
    "kb.delete": "Deleted knowledge base",
    "document.upload": "Uploaded document",
    "document.delete": "Deleted document",
    "document.reprocess": "Reprocessed document",
    "user.role_change": "Changed role",
    "user.deactivate": "Deactivated user",
    "user.reactivate": "Reactivated user",
}
