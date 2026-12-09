"""Role hierarchy, registration bootstrap and the admin user-management API."""

import pytest
from sqlalchemy import select

from app.core.permissions import Permission, Role, has_permission, permissions_for
from app.models import User

ME = "/api/v1/auth/me"
USERS = "/api/v1/admin/users"


# ---------- permission matrix ----------

EXPECTED = {
    Role.VIEWER: {Permission.VIEW_CONTENT, Permission.CHAT},
    Role.MEMBER: {Permission.VIEW_CONTENT, Permission.CHAT, Permission.UPLOAD_DOCUMENTS},
    Role.MANAGER: set(Permission) - {Permission.MANAGE_USERS},
    Role.ADMIN: set(Permission),
}


@pytest.mark.parametrize("role", list(Role))
def test_permission_matrix(role):
    assert set(permissions_for(role)) == EXPECTED[role]


def test_hierarchy_is_cumulative():
    ordered = sorted(Role, key=lambda r: r.level)
    for lower, higher in zip(ordered, ordered[1:], strict=False):
        assert set(permissions_for(lower)) < set(permissions_for(higher))
        assert higher.at_least(lower) and not lower.at_least(higher)
    assert has_permission(Role.ADMIN, Permission.MANAGE_USERS)


# ---------- registration & /me ----------


def test_first_user_becomes_admin_later_sign_ups_are_viewers(client, register_and_login):
    first = register_and_login("first@x.com")
    second = register_and_login("second@x.com")
    me1, me2 = client.get(ME, headers=first).json(), client.get(ME, headers=second).json()
    assert me1["role"] == "admin" and "manage_users" in me1["permissions"]
    # Least privilege: self-registered users can read and chat, not upload.
    assert me2["role"] == "viewer"
    assert me2["permissions"] == ["view_content", "chat"]


def test_default_signup_role_is_configurable(client, register_and_login, settings):
    register_and_login("first@x.com")
    settings.default_signup_role = "member"
    h = register_and_login("second@x.com")
    assert client.get(ME, headers=h).json()["role"] == "member"


# ---------- admin API ----------


def _id(db, email):
    return str(db.scalar(select(User.id).where(User.email == email)))


def test_admin_lists_users_with_activity(client, register_and_login, make_kb):
    admin = register_and_login("admin@x.com")
    register_and_login("member@x.com")
    kb = make_kb(admin)
    client.post(
        f"/api/v1/knowledge-bases/{kb['id']}/documents",
        files={"file": ("a.txt", b"Policy text.", "text/plain")},
        headers=admin,
    )
    users = client.get(USERS, headers=admin).json()
    assert [u["email"] for u in users] == ["admin@x.com", "member@x.com"]
    assert users[0]["documents_uploaded"] == 1 and users[0]["role"] == "admin"
    assert "hashed_password" not in users[0]


@pytest.mark.parametrize("role", ["viewer", "member", "manager"])
def test_non_admins_cannot_use_admin_api(client, register_and_login, login_as, db, role):
    register_and_login("admin@x.com")
    h = login_as(role, f"{role}@x.com")
    assert client.get(USERS, headers=h).status_code == 403
    target = _id(db, "admin@x.com")
    assert client.patch(f"{USERS}/{target}", json={"role": "viewer"}, headers=h).status_code == 403


def test_promote_and_demote_changes_access_immediately(client, register_and_login, db):
    admin = register_and_login("admin@x.com")
    member = register_and_login("m@x.com")
    mid = _id(db, "m@x.com")
    assert (
        client.post("/api/v1/knowledge-bases", json={"name": "X"}, headers=member).status_code
        == 403
    )

    res = client.patch(f"{USERS}/{mid}", json={"role": "manager"}, headers=admin)
    assert res.status_code == 200 and res.json()["role"] == "manager"
    assert (
        client.post("/api/v1/knowledge-bases", json={"name": "X"}, headers=member).status_code
        == 201
    )

    client.patch(f"{USERS}/{mid}", json={"role": "viewer"}, headers=admin)
    assert client.get(ME, headers=member).json()["role"] == "viewer"


def test_deactivated_user_is_locked_out(client, register_and_login, db):
    admin = register_and_login("admin@x.com")
    member = register_and_login("m@x.com")
    res = client.patch(f"{USERS}/{_id(db, 'm@x.com')}", json={"is_active": False}, headers=admin)
    assert res.json()["is_active"] is False
    assert client.get(ME, headers=member).status_code == 403
    login = client.post("/api/v1/auth/login", json={"email": "m@x.com", "password": "Password123"})
    assert login.status_code == 403


def test_admin_cannot_change_themselves(client, register_and_login, db):
    admin = register_and_login("admin@x.com")
    res = client.patch(f"{USERS}/{_id(db, 'admin@x.com')}", json={"role": "viewer"}, headers=admin)
    assert res.status_code == 403


def test_admins_can_change_each_other(client, register_and_login, login_as, db):
    admin = register_and_login("admin@x.com")
    login_as("admin", "admin2@x.com")
    res = client.patch(
        f"{USERS}/{_id(db, 'admin2@x.com')}", json={"role": "manager"}, headers=admin
    )
    assert res.status_code == 200 and res.json()["role"] == "manager"


@pytest.mark.parametrize("change", [{"role": Role.MEMBER}, {"is_active": False}])
def test_service_refuses_to_remove_the_last_active_admin(db, change):
    """Defensive rule below the API: through HTTP an admin can't target themselves, so this
    guards scripts, races and future endpoints."""
    from app.core.exceptions import ConflictError
    from app.schemas.admin import AdminUserUpdate
    from app.services.admin_service import AdminService

    only_admin = User(email="a@x.com", full_name="A", hashed_password="x", role=Role.ADMIN)
    actor = User(email="m@x.com", full_name="M", hashed_password="x", role=Role.MANAGER)
    db.add_all([only_admin, actor])
    db.commit()
    with pytest.raises(ConflictError, match="at least one active admin"):
        AdminService(db).update_user(only_admin.id, AdminUserUpdate(**change), actor)


def test_update_validation(client, register_and_login, db):
    admin = register_and_login("admin@x.com")
    register_and_login("m@x.com")
    url = f"{USERS}/{_id(db, 'm@x.com')}"
    assert client.patch(url, json={}, headers=admin).status_code == 422
    assert client.patch(url, json={"role": "owner"}, headers=admin).status_code == 422
    assert (
        client.patch(
            f"{USERS}/00000000-0000-0000-0000-000000000000", json={"role": "viewer"}, headers=admin
        ).status_code
        == 404
    )


def test_roles_endpoint_describes_hierarchy(client, register_and_login, login_as):
    admin = register_and_login("admin@x.com")
    viewer = login_as("viewer", "v@x.com")
    roles = client.get("/api/v1/roles", headers=viewer).json()
    assert [r["role"] for r in roles] == ["admin", "manager", "member", "viewer"]
    assert "manage_users" in roles[0]["permissions"]
    # Head-counts are for admins only.
    assert all(r["user_count"] is None for r in roles)
    counts = {r["role"]: r["user_count"] for r in client.get("/api/v1/roles", headers=admin).json()}
    assert counts == {"admin": 1, "manager": 0, "member": 0, "viewer": 1}
