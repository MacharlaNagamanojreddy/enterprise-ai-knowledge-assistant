import uuid

from fastapi import APIRouter

from app.api.deps import ContentViewer, DbSession, UserAdmin
from app.core.permissions import Permission, has_permission
from app.schemas.admin import AdminUserRead, AdminUserUpdate, RoleInfo
from app.services.admin_service import AdminService

router = APIRouter(tags=["administration"])


@router.get("/roles", response_model=list[RoleInfo])
def list_roles(user: ContentViewer, db: DbSession):
    """The role hierarchy with each role's permissions. Any role; head-counts are
    included only for admins."""
    return AdminService(db).roles(include_counts=has_permission(user.role, Permission.MANAGE_USERS))


@router.get("/admin/users", response_model=list[AdminUserRead])
def list_users(_: UserAdmin, db: DbSession):
    """All workspace users with activity counts. Admin only."""
    return AdminService(db).list_users()


@router.patch("/admin/users/{user_id}", response_model=AdminUserRead)
def update_user(user_id: uuid.UUID, data: AdminUserUpdate, admin: UserAdmin, db: DbSession):
    """Change a user's role and/or activate/deactivate them. Admin only.
    You can't change yourself, and at least one active admin must remain."""
    return AdminService(db).update_user(user_id, data, admin)
