import uuid
from datetime import datetime

from pydantic import BaseModel, model_validator

from app.core.permissions import Permission, Role


class AdminUserRead(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: Role
    is_active: bool
    created_at: datetime
    documents_uploaded: int
    conversations: int


class AdminUserUpdate(BaseModel):
    role: Role | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def at_least_one(self) -> "AdminUserUpdate":
        if self.role is None and self.is_active is None:
            raise ValueError("Provide role and/or is_active")
        return self


class RoleInfo(BaseModel):
    role: Role
    level: int
    description: str
    permissions: list[Permission]
    user_count: int | None = None  # admins only
