import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class AuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_email: str | None
    action: str
    target_type: str | None
    target_id: str | None
    summary: str
    details: dict[str, Any]
    created_at: datetime


class AuditPage(BaseModel):
    events: list[AuditEventRead]
    actions: list[str]
    next_before: datetime | None  # pass as `before` to load older events
