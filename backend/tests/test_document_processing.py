import uuid

from sqlalchemy import func, select

from app.models import Document, DocumentChunk
from app.rag.embeddings import EmbeddingError, get_embedding_provider
from app.services.document_processing import NO_TEXT_ERROR, UNEXPECTED_ERROR
from tests.fakes import make_docx, make_pdf

KB = "/api/v1/knowledge-bases"
DOCS = "/api/v1/documents"


def _upload(client, h, kb_id, name, content):
    return client.post(
        f"{KB}/{kb_id}/documents",
        files={"file": (name, content, "application/octet-stream")},
        headers=h,
    )


def _chunks(db, doc_id):
    db.expire_all()
    return list(
        db.scalars(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == uuid.UUID(str(doc_id)))
            .order_by(DocumentChunk.chunk_index)
        )
    )


def test_pdf_processed_to_ready_with_page_metadata(
    client, db, register_and_login, make_kb, embedder
):
    h = register_and_login()
    kb = make_kb(h)
    res = _upload(
        client,
        h,
        kb["id"],
        "leave.pdf",
        make_pdf(["Annual leave is 25 days.", "Sick leave is 10 days."]),
    )
    assert res.json()["status"] == "pending"  # response is sent before processing

    doc = client.get(f"{DOCS}/{res.json()['id']}", headers=h).json()
    assert doc["status"] == "ready"
    assert doc["error_message"] is None
    chunks = _chunks(db, doc["id"])
    assert doc["chunk_count"] == len(chunks) == 1
    c = chunks[0]
    assert "Annual leave is 25 days." in c.content and "Sick leave" in c.content
    assert c.chunk_metadata == {"page_start": 1, "page_end": 2}
    assert len(c.embedding) == embedder.dimensions
    assert c.owner_id is not None and str(c.knowledge_base_id) == kb["id"]
    assert embedder.calls == [[c.content]]


def test_docx_and_txt_processed(client, db, register_and_login, make_kb):
    h = register_and_login()
    kb = make_kb(h)
    d1 = _upload(client, h, kb["id"], "a.docx", make_docx(["Remote work: 3 days."])).json()
    d2 = _upload(client, h, kb["id"], "b.txt", b"Expenses need receipts.").json()
    for d in (d1, d2):
        assert client.get(f"{DOCS}/{d['id']}", headers=h).json()["status"] == "ready"
    assert _chunks(db, d1["id"])[0].content == "Remote work: 3 days."


def test_large_document_produces_multiple_chunks(client, db, register_and_login, make_kb, settings):
    h = register_and_login()
    text = " ".join(f"Clause {i} describes a distinct company rule." for i in range(400)).encode()
    doc = _upload(client, h, make_kb(h)["id"], "big.txt", text).json()
    chunks = _chunks(db, doc["id"])
    assert len(chunks) > 3
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert all(c.token_count <= settings.chunk_size_tokens + 5 for c in chunks)


def test_corrupt_file_marked_failed_with_message(client, db, register_and_login, make_kb, embedder):
    h = register_and_login()
    doc = _upload(client, h, make_kb(h)["id"], "bad.pdf", b"%PDF-1.4 broken").json()
    doc = client.get(f"{DOCS}/{doc['id']}", headers=h).json()
    assert doc["status"] == "failed"
    assert "corrupted" in doc["error_message"]
    assert doc["chunk_count"] == 0
    assert embedder.calls == []


def test_document_without_text_fails_cleanly(client, register_and_login, make_kb):
    h = register_and_login()
    doc = _upload(client, h, make_kb(h)["id"], "blank.txt", b"   \n\n  ").json()
    doc = client.get(f"{DOCS}/{doc['id']}", headers=h).json()
    assert doc["status"] == "failed"
    assert doc["error_message"] == NO_TEXT_ERROR


def test_embedding_failure_marks_failed_and_stores_nothing(
    client, db, register_and_login, make_kb, embedder
):
    embedder.fail_with = EmbeddingError("Embedding provider rate limit or quota exceeded")
    h = register_and_login()
    doc = _upload(client, h, make_kb(h)["id"], "a.txt", b"Some policy text.").json()
    doc = client.get(f"{DOCS}/{doc['id']}", headers=h).json()
    assert doc["status"] == "failed"
    assert doc["error_message"] == "Embedding provider rate limit or quota exceeded"
    assert _chunks(db, doc["id"]) == []


def test_unexpected_error_is_not_leaked(client, register_and_login, make_kb, embedder):
    embedder.fail_with = RuntimeError("secret internal detail: key sk-123")
    h = register_and_login()
    doc = _upload(client, h, make_kb(h)["id"], "a.txt", b"Some policy text.").json()
    doc = client.get(f"{DOCS}/{doc['id']}", headers=h).json()
    assert doc["status"] == "failed"
    assert doc["error_message"] == UNEXPECTED_ERROR


def test_reprocess_after_failure_succeeds_and_replaces_chunks(
    client, db, register_and_login, make_kb, embedder
):
    h = register_and_login()
    embedder.fail_with = EmbeddingError("Embedding provider request failed")
    doc = _upload(client, h, make_kb(h)["id"], "a.txt", b"Policy text to embed.").json()
    assert client.get(f"{DOCS}/{doc['id']}", headers=h).json()["status"] == "failed"

    embedder.fail_with = None
    res = client.post(f"{DOCS}/{doc['id']}/reprocess", headers=h)
    assert res.status_code == 202
    after = client.get(f"{DOCS}/{doc['id']}", headers=h).json()
    assert after["status"] == "ready" and after["error_message"] is None

    # Reprocessing a ready document replaces chunks rather than duplicating them.
    client.post(f"{DOCS}/{doc['id']}/reprocess", headers=h)
    assert len(_chunks(db, doc["id"])) == 1


def test_reprocess_rejected_while_pending(client, db, register_and_login, make_kb):
    h = register_and_login()
    doc_id = _upload(client, h, make_kb(h)["id"], "a.txt", b"Policy.").json()["id"]
    d = db.get(Document, uuid.UUID(doc_id))
    d.status = "processing"
    db.commit()
    assert client.post(f"{DOCS}/{doc_id}/reprocess", headers=h).status_code == 409


def test_reprocess_unknown_document_404(client, register_and_login):
    h = register_and_login("o@example.com")
    assert client.post(f"{DOCS}/{uuid.uuid4()}/reprocess", headers=h).status_code == 404


def test_deleting_document_removes_chunks(client, db, register_and_login, make_kb):
    h = register_and_login()
    doc_id = _upload(client, h, make_kb(h)["id"], "a.txt", b"Policy.").json()["id"]
    assert db.scalar(select(func.count()).select_from(DocumentChunk)) == 1
    client.delete(f"{DOCS}/{doc_id}", headers=h)
    assert db.scalar(select(func.count()).select_from(DocumentChunk)) == 0


def test_processor_ignores_deleted_document(processor):
    processor.process(uuid.uuid4())  # must not raise


def test_provider_factory_requires_api_key(settings):
    import pytest

    with pytest.raises(EmbeddingError, match="not configured"):
        get_embedding_provider(settings.model_copy(update={"openai_api_key": ""}))
    with pytest.raises(EmbeddingError, match="Unknown"):
        get_embedding_provider(settings.model_copy(update={"embedding_provider": "nope"}))
