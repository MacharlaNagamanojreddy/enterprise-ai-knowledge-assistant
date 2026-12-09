"""Retrieval tests against real PostgreSQL + pgvector.

SQLite has no vector operators, so this module replaces the shared `engine` fixture with
a PostgreSQL one; every fixture built on it (db, processor, client) follows along.
Set TEST_DATABASE_URL to point elsewhere. Skipped when the database is unreachable.
"""

import os
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from app.db.base import Base
from app.models import Document, DocumentChunk, DocumentStatus, KnowledgeBase, User
from app.rag.retrieval import Retriever

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://kb_user:kb_password@localhost:5432/kb_assistant_test",
)
TABLES = "messages, conversations, document_chunks, documents, knowledge_bases, users"


@pytest.fixture(scope="module")
def _pg_engine():
    eng = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    try:
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
    except OperationalError:
        pytest.skip(f"PostgreSQL test database not reachable at {TEST_DATABASE_URL}")
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture
def engine(_pg_engine):
    yield _pg_engine
    with _pg_engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {TABLES} CASCADE"))


# ---------- helpers ----------


def _user(db, email):
    u = User(email=email, full_name="U", hashed_password="x")
    db.add(u)
    db.flush()
    return u


def _kb(db, user, name=None):
    kb = KnowledgeBase(owner_id=user.id, name=name or f"KB {uuid.uuid4().hex[:8]}")
    db.add(kb)
    db.flush()
    return kb


def _doc(db, embedder, kb, texts, name="doc.txt", status=DocumentStatus.READY, pages=None):
    doc = Document(
        knowledge_base_id=kb.id,
        owner_id=kb.owner_id,
        filename=name,
        content_type="text/plain",
        size_bytes=1,
        storage_path=f"x/{uuid.uuid4()}",
        status=status,
        chunk_count=len(texts),
    )
    db.add(doc)
    db.flush()
    for i, (t, v) in enumerate(zip(texts, embedder.embed_documents(texts), strict=True)):
        meta = {"page_start": pages[i], "page_end": pages[i]} if pages else {}
        db.add(
            DocumentChunk(
                document_id=doc.id,
                knowledge_base_id=kb.id,
                owner_id=kb.owner_id,
                chunk_index=i,
                content=t,
                token_count=len(t.split()),
                embedding=v,
                chunk_metadata=meta,
            )
        )
    db.commit()
    return doc


LEAVE = "Employees receive 25 days of annual leave each year."
EXPENSES = "Expense claims require itemised receipts within 30 days."
SECURITY = "Laptops must use full disk encryption and a screen lock."


# ---------- retriever ----------


def test_most_relevant_chunk_ranks_first(db, embedder):
    user = _user(db, "a@x.com")
    kb = _kb(db, user)
    _doc(db, embedder, kb, [EXPENSES, LEAVE, SECURITY], name="handbook.pdf", pages=[4, 7, 9])

    hits = Retriever(db, embedder).search("how many days of annual leave", top_k=3)
    assert hits[0].content == LEAVE
    assert hits[0].document_name == "handbook.pdf"
    assert (hits[0].page_start, hits[0].page_end) == (7, 7)
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)
    assert 0 < hits[0].score <= 1


def test_workspace_documents_are_searchable_by_everyone(db, embedder):
    """Knowledge bases are shared: a document uploaded by one user answers anyone."""
    _user(db, "alice@x.com")
    bob = _user(db, "bob@x.com")
    _doc(db, embedder, _kb(db, bob), [LEAVE])
    [hit] = Retriever(db, embedder).search(LEAVE)
    assert hit.content == LEAVE


def test_knowledge_base_filter(db, embedder):
    user = _user(db, "a@x.com")
    hr, it = _kb(db, user, "HR"), _kb(db, user, "IT")
    _doc(db, embedder, hr, [LEAVE])
    _doc(db, embedder, it, [LEAVE + " (IT copy)"])
    r = Retriever(db, embedder)
    hits = r.search(LEAVE, knowledge_base_ids=[hr.id])
    assert {h.knowledge_base_id for h in hits} == {hr.id}
    assert len(r.search(LEAVE)) == 2
    assert r.search(LEAVE, knowledge_base_ids=[]) == []


@pytest.mark.parametrize(
    "status", [DocumentStatus.PENDING, DocumentStatus.PROCESSING, DocumentStatus.FAILED]
)
def test_only_ready_documents_are_searched(db, embedder, status):
    user = _user(db, "a@x.com")
    _doc(db, embedder, _kb(db, user), [LEAVE], status=status)
    assert Retriever(db, embedder).search(LEAVE) == []


def test_top_k_limits_results(db, embedder):
    user = _user(db, "a@x.com")
    _doc(
        db,
        embedder,
        _kb(db, user),
        [f"Leave rule number {i} about annual leave." for i in range(10)],
    )
    assert len(Retriever(db, embedder).search("annual leave", top_k=3)) == 3


def test_min_score_filters_irrelevant_chunks(db, embedder):
    user = _user(db, "a@x.com")
    _doc(db, embedder, _kb(db, user), [LEAVE, EXPENSES])
    r = Retriever(db, embedder)
    assert r.search("quantum chromodynamics lattice", min_score=0.2) == []
    assert [h.content for h in r.search("annual leave", min_score=0.2)] == [LEAVE]


def test_blank_query_returns_nothing_without_embedding_call(db, embedder):
    _user(db, "a@x.com")
    assert Retriever(db, embedder).search("   ") == []
    assert embedder.calls == []


def test_filtered_search_fills_top_k_despite_many_rows_outside_scope(db, embedder):
    """With a selective KB filter, a plain HNSW scan can come back short; iterative scan
    keeps searching until top_k rows inside the scope are found."""
    me = _user(db, "me@x.com")
    noise_kb, my_kb = _kb(db, me, "Noise"), _kb(db, me, "Mine")
    _doc(
        db,
        embedder,
        noise_kb,
        [f"Annual leave policy variant {i}." for i in range(400)],
        "noise.txt",
    )
    _doc(db, embedder, my_kb, [f"My leave note {i} about annual leave." for i in range(5)])
    hits = Retriever(db, embedder).search(
        "annual leave policy", knowledge_base_ids=[my_kb.id], top_k=5
    )
    assert len(hits) == 5
    assert all(h.document_name == "doc.txt" for h in hits)


def test_hnsw_index_exists(db):
    row = db.execute(
        text(
            "SELECT indexdef FROM pg_indexes WHERE indexname = 'ix_document_chunks_embedding_hnsw'"
        )
    ).scalar_one()
    assert "hnsw" in row and "vector_cosine_ops" in row


# ---------- API: upload -> process -> search, end to end on PostgreSQL ----------


def _upload(client, h, kb_id, name, content):
    return client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents",
        files={"file": (name, content, "text/plain")},
        headers=h,
    )


def test_search_api_end_to_end(client, register_and_login, make_kb):
    h = register_and_login()
    kb = make_kb(h)
    _upload(client, h, kb["id"], "leave.txt", LEAVE.encode())
    _upload(client, h, kb["id"], "expenses.txt", EXPENSES.encode())

    res = client.post("/api/v1/search", json={"query": "annual leave days"}, headers=h)
    assert res.status_code == 200
    body = res.json()
    assert body["query"] == "annual leave days"
    assert body["results"][0]["document_name"] == "leave.txt"
    assert body["results"][0]["content"] == LEAVE
    assert set(body["results"][0]) >= {"chunk_id", "document_id", "score", "page_start"}


def test_search_api_shared_across_roles(client, register_and_login, make_kb, login_as):
    admin = register_and_login("o@x.com")
    kb = make_kb(admin)
    _upload(client, admin, kb["id"], "leave.txt", LEAVE.encode())
    viewer = login_as("viewer", "v@x.com")
    body = client.post(
        "/api/v1/search", json={"query": LEAVE, "knowledge_base_ids": [kb["id"]]}, headers=viewer
    ).json()
    assert body["results"][0]["document_name"] == "leave.txt"
    missing = {"query": LEAVE, "knowledge_base_ids": [str(uuid.uuid4())]}
    assert client.post("/api/v1/search", json=missing, headers=viewer).status_code == 404


# ---------- /ask end to end on PostgreSQL (fake LLM) ----------


def test_ask_returns_grounded_answer_with_citations(client, register_and_login, make_kb, llm):
    h = register_and_login()
    kb = make_kb(h)
    _upload(client, h, kb["id"], "leave.txt", LEAVE.encode())
    _upload(client, h, kb["id"], "expenses.txt", EXPENSES.encode())
    llm.respond = lambda messages: "Employees receive 25 days of annual leave [1]. See also [5]."

    res = client.post("/api/v1/ask", json={"question": "How much annual leave?"}, headers=h)
    assert res.status_code == 200
    body = res.json()
    assert body["found"] and body["grounded"]
    assert body["answer"] == "Employees receive 25 days of annual leave [1]. See also."
    [cite] = body["citations"]
    assert cite["number"] == 1 and cite["document_name"] == "leave.txt"
    assert cite["excerpt"] == LEAVE
    # The retrieved leave text was actually sent to the model.
    assert LEAVE in llm.calls[0][-1].content


def test_ask_unrelated_question_does_not_call_llm(client, register_and_login, make_kb, llm):
    h = register_and_login()
    _upload(client, h, make_kb(h)["id"], "leave.txt", LEAVE.encode())
    res = client.post("/api/v1/ask", json={"question": "quantum chromodynamics lattice"}, headers=h)
    body = res.json()
    assert not body["found"] and body["citations"] == []
    assert "couldn't find" in body["answer"]
    assert llm.calls == []


def test_ask_answers_any_user_from_shared_documents(
    client, register_and_login, make_kb, llm, login_as
):
    admin = register_and_login("o@x.com")
    _upload(client, admin, make_kb(admin)["id"], "leave.txt", LEAVE.encode())
    viewer = login_as("viewer", "v@x.com")
    llm.respond = lambda m: "Employees receive 25 days [1]."
    body = client.post("/api/v1/ask", json={"question": LEAVE}, headers=viewer).json()
    assert body["found"] and body["citations"][0]["document_name"] == "leave.txt"


# ---------- conversations with RAG on PostgreSQL ----------


def test_conversation_flow_with_history_and_citations(client, register_and_login, make_kb, llm):
    h = register_and_login()
    kb = make_kb(h)
    _upload(client, h, kb["id"], "leave.txt", LEAVE.encode())
    conv = client.post(
        "/api/v1/conversations", json={"knowledge_base_id": kb["id"]}, headers=h
    ).json()

    llm.respond = lambda m: "Employees receive 25 days of annual leave [1]."
    r1 = client.post(
        f"/api/v1/conversations/{conv['id']}/messages",
        json={"content": "How much annual leave do employees get?"},
        headers=h,
    ).json()
    assert r1["found"] and r1["grounded"]
    assert r1["assistant_message"]["citations"][0]["document_name"] == "leave.txt"
    assert r1["conversation"]["title"] == "How much annual leave do employees get?"
    assert r1["conversation"]["message_count"] == 2

    llm.respond = lambda m: "Yes, it is 25 days per year [1]."
    client.post(
        f"/api/v1/conversations/{conv['id']}/messages",
        json={"content": "Is that per year for annual leave?"},
        headers=h,
    )
    # Second call received the first exchange as history.
    roles = [m.role for m in llm.calls[1]]
    assert roles == ["system", "user", "assistant", "user"]
    assert llm.calls[1][1].content == "How much annual leave do employees get?"

    detail = client.get(f"/api/v1/conversations/{conv['id']}", headers=h).json()
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant", "user", "assistant"]
    assert detail["messages"][1]["citations"][0]["excerpt"] == LEAVE
    listed = client.get("/api/v1/conversations", headers=h).json()[0]
    assert listed["message_count"] == 4
    assert listed["last_message_preview"] == "Yes, it is 25 days per year [1]."


def test_conversation_scoped_to_its_knowledge_base(client, register_and_login, make_kb, llm):
    h = register_and_login()
    hr, it = make_kb(h, "HR"), make_kb(h, "IT")
    _upload(client, h, it["id"], "leave.txt", LEAVE.encode())
    conv = client.post(
        "/api/v1/conversations", json={"knowledge_base_id": hr["id"]}, headers=h
    ).json()
    r = client.post(
        f"/api/v1/conversations/{conv['id']}/messages", json={"content": LEAVE}, headers=h
    ).json()
    assert not r["found"] and llm.calls == []


def test_conversation_list_preview_on_postgres(client, register_and_login):
    h = register_and_login()
    conv = client.post("/api/v1/conversations", json={}, headers=h).json()
    client.post(
        f"/api/v1/conversations/{conv['id']}/messages", json={"content": "Unrelated?"}, headers=h
    )
    [listed] = client.get("/api/v1/conversations", headers=h).json()
    assert listed["message_count"] == 2
    assert listed["last_message_preview"].startswith("I couldn't find")


def test_long_first_question_becomes_full_title(client, register_and_login, llm):
    h = register_and_login()
    conv = client.post("/api/v1/conversations", json={}, headers=h).json()
    question = "What is the policy " + "for remote work stipends " * 4
    r = client.post(
        f"/api/v1/conversations/{conv['id']}/messages", json={"content": question}, headers=h
    ).json()
    title = r["conversation"]["title"]
    assert title == " ".join(question.split())  # no stored ellipsis; UI truncates
    assert "…" not in title
