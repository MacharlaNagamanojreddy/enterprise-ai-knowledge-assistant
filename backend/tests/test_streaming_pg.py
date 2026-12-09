"""Streaming answers over server-sent events, on PostgreSQL (hybrid retrieval)."""

import json

from sqlalchemy import select

from app.models import Message, MessageRole
from app.rag.llm import LLMError
from app.rag.prompts import NO_ANSWER_SENTINEL
from tests.test_retrieval_pg import LEAVE, _pg_engine, _upload, engine  # noqa: F401

C = "/api/v1/conversations"


def _events(body: str) -> list[tuple[str, dict]]:
    out = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        out.append((lines["event"], json.loads(lines["data"])))
    return out


def _setup(client, register_and_login, make_kb):
    h = register_and_login()
    kb = make_kb(h)
    _upload(client, h, kb["id"], "leave.txt", LEAVE.encode())
    conv = client.post(C, json={"knowledge_base_id": kb["id"]}, headers=h).json()
    return h, conv


def test_stream_sends_tokens_then_saved_answer(client, register_and_login, make_kb, llm, db):
    h, conv = _setup(client, register_and_login, make_kb)
    llm.respond = lambda m: "Employees receive 25 days of annual leave [1]. Ignore [7]."
    res = client.post(
        f"{C}/{conv['id']}/messages/stream", json={"content": "Annual leave?"}, headers=h
    )
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/event-stream")

    events = _events(res.text)
    tokens = "".join(e[1]["text"] for e in events if e[0] == "token")
    assert tokens == "Employees receive 25 days of annual leave [1]. Ignore [7]."
    kind, done = events[-1]
    assert kind == "done"
    # The final text is the verified one: the invented [7] is removed.
    assert (
        done["assistant_message"]["content"]
        == "Employees receive 25 days of annual leave [1]. Ignore."
    )
    assert done["assistant_message"]["citations"][0]["document_name"] == "leave.txt"
    assert done["found"] and done["grounded"]

    db.expire_all()
    saved = db.scalar(select(Message).where(Message.role == MessageRole.ASSISTANT))
    assert saved.found is True and saved.grounded is True
    assert saved.latency_ms is not None and saved.model == "fake-llm"


def test_stream_never_shows_the_no_answer_sentinel(client, register_and_login, make_kb, llm):
    h, conv = _setup(client, register_and_login, make_kb)
    llm.respond = lambda m: NO_ANSWER_SENTINEL
    events = _events(
        client.post(
            f"{C}/{conv['id']}/messages/stream", json={"content": "Annual leave?"}, headers=h
        ).text
    )
    assert [e[0] for e in events] == ["done"]
    assert not events[0][1]["found"]
    assert "couldn't find" in events[0][1]["assistant_message"]["content"]


def test_stream_unrelated_question_skips_llm(client, register_and_login, make_kb, llm):
    h, conv = _setup(client, register_and_login, make_kb)
    events = _events(
        client.post(
            f"{C}/{conv['id']}/messages/stream",
            json={"content": "quantum chromodynamics"},
            headers=h,
        ).text
    )
    assert [e[0] for e in events] == ["done"] and llm.calls == []


def test_stream_error_saves_nothing(client, register_and_login, make_kb, llm, db):
    h, conv = _setup(client, register_and_login, make_kb)
    llm.fail_with = LLMError("Language model rate limit or quota exceeded")
    events = _events(
        client.post(
            f"{C}/{conv['id']}/messages/stream", json={"content": "Annual leave?"}, headers=h
        ).text
    )
    assert events == [("error", {"detail": "Language model rate limit or quota exceeded"})]
    db.expire_all()
    assert db.scalar(select(Message)) is None


def test_stream_other_users_conversation_is_404(client, register_and_login, make_kb, login_as):
    _, conv = _setup(client, register_and_login, make_kb)
    other = login_as("viewer", "v@x.com")
    res = client.post(f"{C}/{conv['id']}/messages/stream", json={"content": "x"}, headers=other)
    assert res.status_code == 404


def test_blocking_send_also_records_analytics(client, register_and_login, make_kb, llm, db):
    h, conv = _setup(client, register_and_login, make_kb)
    llm.respond = lambda m: "25 days [1]."
    client.post(f"{C}/{conv['id']}/messages", json={"content": "Annual leave?"}, headers=h)
    db.expire_all()
    saved = db.scalar(select(Message).where(Message.role == MessageRole.ASSISTANT))
    assert (saved.found, saved.grounded, saved.model) == (True, True, "fake-llm")
