from pathlib import Path

from sqlalchemy import select

from app.models import Document

KB = "/api/v1/knowledge-bases"
DOCS = "/api/v1/documents"

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
DOCX = b"PK\x03\x04" + b"\x00" * 64


def _upload(client, h, kb_id, name="notes.txt", content=b"Annual leave is 25 days.", ctype=None):
    files = {"file": (name, content, ctype or "application/octet-stream")}
    return client.post(f"{KB}/{kb_id}/documents", files=files, headers=h)


def _stored_files(settings) -> list[Path]:
    root = Path(settings.upload_dir)
    return [p for p in root.rglob("*") if p.is_file()] if root.exists() else []


def test_upload_each_supported_type(client, register_and_login, make_kb, settings):
    h = register_and_login()
    kb = make_kb(h)
    for name, content, ctype in [
        ("notes.txt", b"hello world", "text/plain"),
        ("Policy.PDF", PDF, "application/pdf"),
        (
            "handbook.docx",
            DOCX,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
    ]:
        res = _upload(client, h, kb["id"], name, content)
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["filename"] == name
        assert body["content_type"] == ctype  # decided server-side, not by the client
        assert body["size_bytes"] == len(content)
        assert body["status"] == "pending"
        assert "storage_path" not in body
    assert len(_stored_files(settings)) == 3
    assert client.get(f"{KB}/{kb['id']}", headers=h).json()["document_count"] == 3


def test_file_stored_under_generated_name_not_user_filename(
    client, db, register_and_login, make_kb, settings
):
    h = register_and_login()
    kb = make_kb(h)
    res = _upload(client, h, kb["id"], name="../../etc/evil.txt")
    assert res.status_code == 201
    assert res.json()["filename"] == "evil.txt"
    doc = db.scalar(select(Document))
    assert doc.storage_path == f"{doc.owner_id}/{doc.id}.txt"
    stored = _stored_files(settings)
    assert len(stored) == 1
    assert stored[0].resolve().is_relative_to(Path(settings.upload_dir).resolve())
    assert stored[0].read_bytes() == b"Annual leave is 25 days."


def test_rejects_unsupported_extension(client, register_and_login, make_kb, settings):
    h = register_and_login()
    kb = make_kb(h)
    res = _upload(client, h, kb["id"], name="run.exe", content=b"MZ\x90")
    assert res.status_code == 422
    assert "Unsupported file type" in res.json()["detail"]
    assert _stored_files(settings) == []


def test_rejects_content_that_does_not_match_extension(client, register_and_login, make_kb):
    h = register_and_login()
    kb = make_kb(h)
    assert _upload(client, h, kb["id"], "fake.pdf", b"just text").status_code == 422
    assert _upload(client, h, kb["id"], "fake.docx", PDF).status_code == 422
    assert _upload(client, h, kb["id"], "bin.txt", b"abc\x00def").status_code == 422
    assert (
        _upload(client, h, kb["id"], "latin1.txt", "café".encode("latin-1") + b" more").status_code
        == 422
    )


def test_rejects_empty_and_oversized_files(client, register_and_login, make_kb, settings):
    h = register_and_login()
    kb = make_kb(h)
    assert _upload(client, h, kb["id"], content=b"").status_code == 422
    too_big = b"a" * (settings.max_upload_size_mb * 1024 * 1024 + 1)
    res = _upload(client, h, kb["id"], content=too_big)
    assert res.status_code == 413
    assert _stored_files(settings) == []


def test_upload_requires_file_field(client, register_and_login, make_kb):
    h = register_and_login()
    kb = make_kb(h)
    assert client.post(f"{KB}/{kb['id']}/documents", headers=h).status_code == 422


def test_list_get_and_filter_documents(client, register_and_login, make_kb):
    h = register_and_login()
    kb1, kb2 = make_kb(h, name="One"), make_kb(h, name="Two")
    d1 = _upload(client, h, kb1["id"]).json()
    _upload(client, h, kb2["id"])

    assert len(client.get(DOCS, headers=h).json()) == 2
    in_kb1 = client.get(f"{KB}/{kb1['id']}/documents", headers=h).json()
    assert [d["id"] for d in in_kb1] == [d1["id"]]
    assert len(client.get(DOCS, params={"knowledge_base_id": kb2["id"]}, headers=h).json()) == 1
    # Processing runs in the background after upload, so both are ready by now.
    assert len(client.get(DOCS, params={"status_filter": "ready"}, headers=h).json()) == 2
    assert client.get(DOCS, params={"status_filter": "failed"}, headers=h).json() == []
    assert client.get(DOCS, params={"status_filter": "bogus"}, headers=h).status_code == 422
    assert client.get(f"{DOCS}/{d1['id']}", headers=h).json()["filename"] == "notes.txt"


def test_documents_visible_to_every_role_with_uploader(
    client, register_and_login, make_kb, login_as
):
    admin = register_and_login("owner@example.com")
    doc = _upload(client, admin, make_kb(admin)["id"]).json()
    assert doc["uploaded_by"] == "Test User"
    viewer = login_as("viewer", "v@example.com")
    assert [d["id"] for d in client.get(DOCS, headers=viewer).json()] == [doc["id"]]
    assert client.get(f"{DOCS}/{doc['id']}", headers=viewer).status_code == 200


def test_viewer_cannot_upload_delete_or_reprocess(client, register_and_login, make_kb, login_as):
    admin = register_and_login("owner@example.com")
    kb = make_kb(admin)
    doc = _upload(client, admin, kb["id"]).json()
    viewer = login_as("viewer", "v@example.com")
    assert _upload(client, viewer, kb["id"]).status_code == 403
    assert client.delete(f"{DOCS}/{doc['id']}", headers=viewer).status_code == 403
    assert client.post(f"{DOCS}/{doc['id']}/reprocess", headers=viewer).status_code == 403


def test_member_manages_only_own_uploads(client, register_and_login, make_kb, login_as):
    admin = register_and_login("owner@example.com")
    kb = make_kb(admin)
    admins_doc = _upload(client, admin, kb["id"], name="admin.txt").json()
    member = login_as("member", "m@example.com")
    own = _upload(client, member, kb["id"], name="mine.txt")
    assert own.status_code == 201

    res = client.delete(f"{DOCS}/{admins_doc['id']}", headers=member)
    assert res.status_code == 403 and "only manage documents you uploaded" in res.json()["detail"]
    assert client.post(f"{DOCS}/{admins_doc['id']}/reprocess", headers=member).status_code == 403
    assert client.post(f"{DOCS}/{own.json()['id']}/reprocess", headers=member).status_code == 202
    assert client.delete(f"{DOCS}/{own.json()['id']}", headers=member).status_code == 204


def test_manager_manages_anyones_documents(client, register_and_login, make_kb, login_as):
    admin = register_and_login("owner@example.com")
    kb = make_kb(admin)
    member = login_as("member", "m@example.com")
    members_doc = _upload(client, member, kb["id"]).json()
    manager = login_as("manager", "mgr@example.com")
    assert client.delete(f"{DOCS}/{members_doc['id']}", headers=manager).status_code == 204


def test_delete_document_removes_row_and_file(client, register_and_login, make_kb, settings):
    h = register_and_login()
    doc = _upload(client, h, make_kb(h)["id"]).json()
    assert len(_stored_files(settings)) == 1
    assert client.delete(f"{DOCS}/{doc['id']}", headers=h).status_code == 204
    assert client.get(f"{DOCS}/{doc['id']}", headers=h).status_code == 404
    assert _stored_files(settings) == []


def test_delete_kb_removes_its_documents_and_files(client, register_and_login, make_kb, settings):
    h = register_and_login()
    kb, keep = make_kb(h, name="Gone"), make_kb(h, name="Kept")
    _upload(client, h, kb["id"])
    _upload(client, h, kb["id"], name="b.txt")
    kept = _upload(client, h, keep["id"]).json()

    assert client.delete(f"{KB}/{kb['id']}", headers=h).status_code == 204
    remaining = client.get(DOCS, headers=h).json()
    assert [d["id"] for d in remaining] == [kept["id"]]
    assert len(_stored_files(settings)) == 1


def test_file_removed_if_database_write_fails(
    client, db, register_and_login, make_kb, settings, monkeypatch
):
    h = register_and_login()
    kb = make_kb(h)

    def boom():
        raise RuntimeError("db down")

    monkeypatch.setattr(db, "commit", boom)
    import pytest

    with pytest.raises(RuntimeError):
        _upload(client, h, kb["id"])
    assert _stored_files(settings) == []
