import uuid

import pytest

KB = "/api/v1/knowledge-bases"


def test_requires_authentication(client):
    assert client.get(KB).status_code == 401
    assert client.post(KB, json={"name": "x"}).status_code == 401


def test_create_and_get(client, register_and_login, make_kb):
    h = register_and_login()
    kb = make_kb(h, name="  HR   Policies ", description="  Leave and benefits ")
    assert kb["name"] == "HR Policies"
    assert kb["description"] == "Leave and benefits"
    assert kb["document_count"] == 0
    res = client.get(f"{KB}/{kb['id']}", headers=h)
    assert res.status_code == 200
    assert res.json()["id"] == kb["id"]


def test_duplicate_name_case_insensitive(client, register_and_login, make_kb):
    h = register_and_login()
    make_kb(h, name="Engineering")
    res = client.post(KB, json={"name": "engineering"}, headers=h)
    assert res.status_code == 409


def test_knowledge_bases_are_shared_across_the_workspace(
    client, register_and_login, make_kb, login_as
):
    admin = register_and_login("a@example.com")
    make_kb(admin, name="A1")
    make_kb(admin, name="A2")
    viewer = login_as("viewer", "v@example.com")
    listed = client.get(KB, headers=viewer).json()
    assert {kb["name"] for kb in listed} == {"A1", "A2"}
    assert {kb["created_by"] for kb in listed} == {"Test User"}


def test_rename_and_clear_description(client, register_and_login, make_kb):
    h = register_and_login()
    kb = make_kb(h, description="old")
    res = client.patch(f"{KB}/{kb['id']}", json={"name": "Renamed", "description": None}, headers=h)
    assert res.status_code == 200
    assert res.json()["name"] == "Renamed"
    assert res.json()["description"] is None


def test_rename_to_existing_name_conflicts(client, register_and_login, make_kb):
    h = register_and_login()
    make_kb(h, name="One")
    two = make_kb(h, name="Two")
    assert client.patch(f"{KB}/{two['id']}", json={"name": "ONE"}, headers=h).status_code == 409


def test_rename_same_name_different_case_allowed(client, register_and_login, make_kb):
    h = register_and_login()
    kb = make_kb(h, name="finance")
    res = client.patch(f"{KB}/{kb['id']}", json={"name": "Finance"}, headers=h)
    assert res.status_code == 200 and res.json()["name"] == "Finance"


def test_update_validation(client, register_and_login, make_kb):
    h = register_and_login()
    kb = make_kb(h)
    assert client.patch(f"{KB}/{kb['id']}", json={}, headers=h).status_code == 422
    assert client.patch(f"{KB}/{kb['id']}", json={"name": "   "}, headers=h).status_code == 422
    assert client.patch(f"{KB}/{kb['id']}", json={"name": None}, headers=h).status_code == 422
    assert client.post(KB, json={"name": "x" * 121}, headers=h).status_code == 422


@pytest.mark.parametrize("role", ["viewer", "member"])
def test_only_managers_and_admins_change_knowledge_bases(
    client, register_and_login, make_kb, login_as, role
):
    admin = register_and_login("owner@example.com")
    kb_id = make_kb(admin)["id"]
    h = login_as(role, f"{role}@example.com")

    assert client.get(f"{KB}/{kb_id}", headers=h).status_code == 200
    assert client.get(f"{KB}/{kb_id}/documents", headers=h).status_code == 200
    assert client.post(KB, json={"name": "New"}, headers=h).status_code == 403
    assert client.patch(f"{KB}/{kb_id}", json={"name": "x"}, headers=h).status_code == 403
    assert client.delete(f"{KB}/{kb_id}", headers=h).status_code == 403
    assert client.get(f"{KB}/{kb_id}", headers=admin).json()["name"] == "HR Policies"


def test_manager_can_change_any_knowledge_base(client, register_and_login, make_kb, login_as):
    admin = register_and_login("owner@example.com")
    kb_id = make_kb(admin)["id"]
    manager = login_as("manager", "m@example.com")
    assert (
        client.patch(f"{KB}/{kb_id}", json={"name": "Renamed"}, headers=manager).status_code == 200
    )
    assert client.post(KB, json={"name": "Manager KB"}, headers=manager).status_code == 201
    assert client.delete(f"{KB}/{kb_id}", headers=manager).status_code == 204


def test_403_message_names_the_role(client, register_and_login, login_as):
    register_and_login("owner@example.com")
    res = client.post(KB, json={"name": "x"}, headers=login_as("viewer", "v@example.com"))
    assert res.status_code == 403
    assert "viewer" in res.json()["detail"]


def test_unknown_and_malformed_ids(client, register_and_login):
    h = register_and_login()
    assert client.get(f"{KB}/{uuid.uuid4()}", headers=h).status_code == 404
    assert client.get(f"{KB}/not-a-uuid", headers=h).status_code == 422


def test_delete(client, register_and_login, make_kb):
    h = register_and_login()
    kb = make_kb(h)
    assert client.delete(f"{KB}/{kb['id']}", headers=h).status_code == 204
    assert client.get(f"{KB}/{kb['id']}", headers=h).status_code == 404
