"""Answer feedback, the source viewer API and login rate limiting (SQLite)."""

import uuid

import pytest
from sqlalchemy import select

from app.core.rate_limit import LoginRateLimiter
from app.models import Conversation, Message, MessageRole, User

# ---------- feedback ----------


def _answer(db, email):
    user = db.scalar(select(User).where(User.email == email))
    conv = Conversation(owner_id=user.id, title="Q")
    db.add(conv)
    db.flush()
    msg = Message(
        conversation_id=conv.id, role=MessageRole.ASSISTANT, content="25 days [1].", citations=[]
    )
    q = Message(conversation_id=conv.id, role=MessageRole.USER, content="Leave?", citations=[])
    db.add_all([msg, q])
    db.commit()
    return msg, q


def test_feedback_set_change_and_clear(client, db, register_and_login):
    h = register_and_login("a@x.com")
    msg, _ = _answer(db, "a@x.com")
    url = f"/api/v1/messages/{msg.id}/feedback"
    res = client.put(url, json={"value": -1, "comment": "Missing carry-over rule"}, headers=h)
    assert res.status_code == 200 and res.json()["feedback"] == -1
    db.expire_all()
    assert db.get(Message, msg.id).feedback_comment == "Missing carry-over rule"
    assert client.put(url, json={"value": 1}, headers=h).json()["feedback"] == 1
    db.expire_all()
    assert db.get(Message, msg.id).feedback_comment is None  # comments only kept for 👎
    assert client.put(url, json={"value": None}, headers=h).json()["feedback"] is None


def test_feedback_validation_and_ownership(client, db, register_and_login):
    owner = register_and_login("a@x.com")
    other = register_and_login("b@x.com")
    msg, question = _answer(db, "a@x.com")
    url = f"/api/v1/messages/{msg.id}/feedback"
    assert client.put(url, json={"value": 5}, headers=owner).status_code == 422
    assert client.put(url, json={"value": 1}, headers=other).status_code == 404
    assert (
        client.put(
            f"/api/v1/messages/{question.id}/feedback", json={"value": 1}, headers=owner
        ).status_code
        == 404
    )
    assert (
        client.put(
            f"/api/v1/messages/{uuid.uuid4()}/feedback", json={"value": 1}, headers=owner
        ).status_code
        == 404
    )


# ---------- source viewer ----------


def test_source_view_returns_passage_with_neighbours(client, register_and_login, make_kb, settings):
    settings.chunk_size_tokens, settings.chunk_overlap_tokens = 60, 0
    h = register_and_login()
    kb = make_kb(h)
    text = " ".join(f"Clause {i} sets out a separate rule for travel." for i in range(40)).encode()
    doc = client.post(
        f"/api/v1/knowledge-bases/{kb['id']}/documents",
        files={"file": ("travel.txt", text, "text/plain")},
        headers=h,
    ).json()
    res = client.get(f"/api/v1/documents/{doc['id']}/chunks/2", headers=h)
    assert res.status_code == 200
    body = res.json()
    assert body["focus_index"] == 2
    assert [c["chunk_index"] for c in body["chunks"]] == [1, 2, 3]
    assert body["document"]["filename"] == "travel.txt"
    assert body["total_chunks"] > 3
    assert [
        c["chunk_index"]
        for c in client.get(f"/api/v1/documents/{doc['id']}/chunks/0?context=0", headers=h).json()[
            "chunks"
        ]
    ] == [0]
    assert client.get(f"/api/v1/documents/{doc['id']}/chunks/999", headers=h).status_code == 404
    assert (
        client.get(f"/api/v1/documents/{doc['id']}/chunks/1?context=9", headers=h).status_code
        == 422
    )


def test_source_view_requires_auth(client):
    assert client.get(f"/api/v1/documents/{uuid.uuid4()}/chunks/0").status_code == 401


# ---------- rate limiting ----------


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_limiter_blocks_after_max_failures_and_window_expires():
    clock = Clock()
    lim = LoginRateLimiter(max_failures=3, window_seconds=60, clock=clock)
    for _ in range(3):
        assert lim.retry_after("k") == 0
        lim.record_failure("k")
    assert 1 <= lim.retry_after("k") <= 61
    assert lim.retry_after("other") == 0  # keys are independent
    clock.now += 61
    assert lim.retry_after("k") == 0


def test_limiter_reset_clears_failures():
    lim = LoginRateLimiter(max_failures=1)
    lim.record_failure("k")
    assert lim.retry_after("k") > 0
    lim.reset("k")
    assert lim.retry_after("k") == 0


def test_login_is_throttled_after_repeated_failures(client, register_and_login):
    register_and_login("a@x.com")
    bad = {"email": "a@x.com", "password": "WrongPass1"}
    for _ in range(5):
        assert client.post("/api/v1/auth/login", json=bad).status_code == 401
    res = client.post("/api/v1/auth/login", json=bad)
    assert res.status_code == 429
    assert int(res.headers["retry-after"]) > 0
    assert "Too many failed sign-in attempts" in res.json()["detail"]
    # Even the right password waits until the window passes.
    good = {"email": "a@x.com", "password": "Password123"}
    assert client.post("/api/v1/auth/login", json=good).status_code == 429


def test_successful_login_resets_the_counter(client, register_and_login):
    register_and_login("a@x.com")
    bad = {"email": "a@x.com", "password": "WrongPass1"}
    for _ in range(4):
        client.post("/api/v1/auth/login", json=bad)
    assert (
        client.post(
            "/api/v1/auth/login", json={"email": "a@x.com", "password": "Password123"}
        ).status_code
        == 200
    )
    for _ in range(4):
        assert client.post("/api/v1/auth/login", json=bad).status_code == 401


@pytest.mark.parametrize("email", ["x@x.com", "y@x.com"])
def test_throttle_is_per_email(client, register_and_login, email):
    register_and_login("a@x.com")
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"email": "a@x.com", "password": "WrongPass1"})
    res = client.post("/api/v1/auth/login", json={"email": email, "password": "WrongPass1"})
    assert res.status_code == 401
