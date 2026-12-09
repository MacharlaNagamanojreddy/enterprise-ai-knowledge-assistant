"""Conversation CRUD, dashboard and system info (SQLite; the RAG call is covered on PG)."""

import uuid

import pytest

from app.api.deps import get_llm_factory
from app.core.exceptions import ServiceUnavailableError

C = "/api/v1/conversations"


def test_requires_auth(client):
    assert client.get(C).status_code == 401
    assert client.get("/api/v1/dashboard").status_code == 401
    assert client.get("/api/v1/system/info").status_code == 401


def test_create_list_get_rename_delete(client, register_and_login, make_kb):
    h = register_and_login()
    kb = make_kb(h)
    conv = client.post(C, json={"knowledge_base_id": kb["id"]}, headers=h).json()
    assert conv["title"] == "New conversation"
    assert conv["knowledge_base_name"] == "HR Policies"
    assert conv["message_count"] == 0

    assert [c["id"] for c in client.get(C, headers=h).json()] == [conv["id"]]
    detail = client.get(f"{C}/{conv['id']}", headers=h).json()
    assert detail["messages"] == []

    renamed = client.patch(f"{C}/{conv['id']}", json={"title": "  Leave   questions "}, headers=h)
    assert renamed.json()["title"] == "Leave questions"
    assert client.patch(f"{C}/{conv['id']}", json={"title": " "}, headers=h).status_code == 422

    assert client.delete(f"{C}/{conv['id']}", headers=h).status_code == 204
    assert client.get(f"{C}/{conv['id']}", headers=h).status_code == 404


def test_create_with_title_and_without_kb(client, register_and_login):
    h = register_and_login()
    conv = client.post(C, json={"title": "Onboarding"}, headers=h).json()
    assert conv["title"] == "Onboarding" and conv["knowledge_base_id"] is None


def test_any_role_can_chat_scoped_to_a_shared_kb(client, register_and_login, make_kb, login_as):
    admin = register_and_login("o@x.com")
    kb = make_kb(admin)
    viewer = login_as("viewer", "v@x.com")
    assert client.post(C, json={"knowledge_base_id": kb["id"]}, headers=viewer).status_code == 201
    missing = {"knowledge_base_id": str(uuid.uuid4())}
    assert client.post(C, json=missing, headers=viewer).status_code == 404


def test_conversations_isolated(client, register_and_login):
    a, b = register_and_login("a@x.com"), register_and_login("b@x.com")
    conv = client.post(C, json={}, headers=a).json()
    assert client.get(C, headers=b).json() == []
    for method, url, kw in [
        ("get", f"{C}/{conv['id']}", {}),
        ("patch", f"{C}/{conv['id']}", {"json": {"title": "x"}}),
        ("delete", f"{C}/{conv['id']}", {}),
        ("post", f"{C}/{conv['id']}/messages", {"json": {"content": "hi"}}),
    ]:
        assert getattr(client, method)(url, headers=b, **kw).status_code == 404


def test_send_validation(client, register_and_login):
    h = register_and_login()
    conv = client.post(C, json={}, headers=h).json()
    for body in ({}, {"content": "   "}, {"content": "x" * 2001}):
        assert client.post(f"{C}/{conv['id']}/messages", json=body, headers=h).status_code == 422
    assert (
        client.post(f"{C}/{uuid.uuid4()}/messages", json={"content": "x"}, headers=h).status_code
        == 404
    )


def test_ai_unavailable_returns_503_and_stores_nothing(client, register_and_login):
    h = register_and_login()
    conv = client.post(C, json={}, headers=h).json()

    def factory():
        def raise_():
            raise ServiceUnavailableError("Language model is not configured")

        return raise_

    client.app.dependency_overrides[get_llm_factory] = factory
    # Retrieval finds nothing on an empty account, so make the embedder path fail too:
    from app.api.deps import get_embedder_factory

    client.app.dependency_overrides[get_embedder_factory] = factory
    res = client.post(f"{C}/{conv['id']}/messages", json={"content": "hi"}, headers=h)
    assert res.status_code == 503
    assert client.get(f"{C}/{conv['id']}", headers=h).json()["messages"] == []


def test_listing_and_crud_work_without_ai_configured(client, register_and_login):
    def broken():
        raise AssertionError("AI provider must not be created for CRUD")

    from app.api.deps import get_embedder_factory

    client.app.dependency_overrides[get_llm_factory] = lambda: broken
    client.app.dependency_overrides[get_embedder_factory] = lambda: broken
    h = register_and_login()
    conv = client.post(C, json={}, headers=h).json()
    assert client.get(C, headers=h).status_code == 200
    assert client.get(f"{C}/{conv['id']}", headers=h).status_code == 200


def test_dashboard_counts(client, register_and_login, make_kb):
    h = register_and_login()
    kb = make_kb(h)
    client.post(
        f"/api/v1/knowledge-bases/{kb['id']}/documents",
        files={"file": ("a.txt", b"Leave policy text.", "text/plain")},
        headers=h,
    )
    client.post(
        f"/api/v1/knowledge-bases/{kb['id']}/documents",
        files={"file": ("b.pdf", b"%PDF-1.4 broken", "application/pdf")},
        headers=h,
    )
    client.post(C, json={"title": "Chat"}, headers=h)

    d = client.get("/api/v1/dashboard", headers=h).json()
    assert d["total_documents"] == 2
    assert d["total_knowledge_bases"] == 1
    assert d["total_conversations"] == 1
    assert d["total_chunks"] == 1
    assert d["documents_by_status"] == {"pending": 0, "processing": 0, "ready": 1, "failed": 1}
    assert len(d["recent_documents"]) == 2
    assert d["recent_conversations"][0]["title"] == "Chat"


def test_dashboard_content_is_workspace_wide_but_chats_are_personal(
    client, register_and_login, make_kb
):
    a, b = register_and_login("a@x.com"), register_and_login("b@x.com")
    make_kb(a)
    client.post(C, json={"title": "A's chat"}, headers=a)
    d = client.get("/api/v1/dashboard", headers=b).json()
    assert d["total_knowledge_bases"] == 1
    assert d["total_conversations"] == 0 and d["recent_conversations"] == []
    assert d["total_users"] is None  # user counts are admin-only
    assert client.get("/api/v1/dashboard", headers=a).json()["total_users"] == 2
    assert len(d["uploads_last_14_days"]) == 14
    assert set(d["documents_by_type"]) == {"PDF", "DOCX", "TXT"}


def test_system_info_has_no_secrets(client, register_and_login, settings):
    settings.openai_api_key = "sk-test-secret-value"
    info = client.get("/api/v1/system/info", headers=register_and_login()).json()
    assert info["ai_configured"] is True
    assert info["allowed_file_types"] == ["PDF", "DOCX", "TXT"]
    assert "sk-test-secret-value" not in str(info)
    assert not any("key" in k for k in info)


@pytest.mark.parametrize("title", ["x" * 201])
def test_title_length(client, register_and_login, title):
    assert client.post(C, json={"title": title}, headers=register_and_login()).status_code == 422
