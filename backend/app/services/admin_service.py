"""User administration: list users, change roles, (de)activate accounts.

Safeguards: admins cannot change their own role or deactivate themselves, and the
workspace always keeps at least one active admin. Users are deactivated rather than
deleted, because shared knowledge bases and documents reference their creator.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, PermissionDeniedError
from app.core.permissions import ROLE_DESCRIPTIONS, Role, permissions_for
from app.models.conversation import Conversation
from app.models.document import Document
from app.models.user import User
from app.schemas.admin import AdminUserRead, AdminUserUpdate, RoleInfo
from app.services import audit_service


class AdminService:
    def __init__(self, db: Session):
        self.db = db

    def list_users(self) -> list[AdminUserRead]:
        docs = (
            select(Document.owner_id, func.count(Document.id).label("n"))
            .group_by(Document.owner_id)
            .subquery()
        )
        convs = (
            select(Conversation.owner_id, func.count(Conversation.id).label("n"))
            .group_by(Conversation.owner_id)
            .subquery()
        )
        rows = self.db.execute(
            select(User, func.coalesce(docs.c.n, 0), func.coalesce(convs.c.n, 0))
            .outerjoin(docs, docs.c.owner_id == User.id)
            .outerjoin(convs, convs.c.owner_id == User.id)
            .order_by(
                User.created_at, User.email
            )  # email: stable tie-break for same-second sign-ups
        ).all()
        return [self._read(u, d, c) for u, d, c in rows]

    def update_user(self, user_id: uuid.UUID, data: AdminUserUpdate, actor: User) -> AdminUserRead:
        target = self.db.get(User, user_id)
        if target is None:
            raise NotFoundError("User not found")
        if target.id == actor.id:
            raise PermissionDeniedError("You can't change your own role or status")

        new_role = data.role if data.role is not None else target.role
        new_active = data.is_active if data.is_active is not None else target.is_active
        removes_admin = (
            target.role == Role.ADMIN
            and target.is_active
            and (new_role != Role.ADMIN or not new_active)
        )
        if removes_admin and self._active_admins() <= 1:
            raise ConflictError("The workspace must keep at least one active admin")

        old_role, old_active = target.role, target.is_active
        target.role, target.is_active = new_role, new_active
        self.db.commit()
        if new_role != old_role:
            audit_service.record(
                self.db,
                actor,
                "user.role_change",
                f"Changed {target.email} from {old_role.value} to {new_role.value}",
                target_type="user",
                target_id=target.id,
                old=old_role.value,
                new=new_role.value,
            )
        if new_active != old_active:
            verb = "reactivate" if new_active else "deactivate"
            audit_service.record(
                self.db,
                actor,
                f"user.{verb}",
                f"{verb.capitalize()}d {target.email}",
                target_type="user",
                target_id=target.id,
            )
        return next(u for u in self.list_users() if u.id == target.id)

    def roles(self, include_counts: bool = True) -> list[RoleInfo]:
        counts = dict(
            self.db.execute(
                select(User.role, func.count(User.id))
                .where(User.is_active.is_(True))
                .group_by(User.role)
            ).all()
        )
        return [
            RoleInfo(
                role=r,
                level=r.level,
                description=ROLE_DESCRIPTIONS[r],
                permissions=permissions_for(r),
                user_count=counts.get(r, 0) if include_counts else None,
            )
            for r in sorted(Role, key=lambda r: -r.level)
        ]

    def _active_admins(self) -> int:
        return (
            self.db.scalar(
                select(func.count(User.id)).where(User.role == Role.ADMIN, User.is_active.is_(True))
            )
            or 0
        )

    @staticmethod
    def _read(u: User, docs: int, convs: int) -> AdminUserRead:
        return AdminUserRead(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=u.role,
            is_active=u.is_active,
            created_at=u.created_at,
            documents_uploaded=int(docs),
            conversations=int(convs),
        )
