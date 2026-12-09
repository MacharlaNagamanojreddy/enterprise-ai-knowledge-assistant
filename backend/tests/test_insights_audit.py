"""Insights analytics (Manager+) and the audit log (Admin)."""

import datetime as dt

import pytest
from sqlalchemy import select

from app.models import Conversation, Message, MessageRole, User

INSIGHTS = "/api/v1/insights"
AUDIT = "/api/v1/admin/audit"


def _exchange(
    db,
    owner,
    question,
    *,
    found=True,
    grounded=True,
    feedback=None,
    comment=None,
    latency=500,
    cites=("d1",),
    at=None,
):
    conv = Conversation(owner_id=owner.id, title=question[:50])
    db.add(conv)
    db.flush()
    t = at or dt.datetime.now(dt.UTC)
    citations = [{"document_id": d, "document_name": f"{d}.pdf"} for d in (cites if found else ())]
    db.add_all(
        [
            Message(
                conversation_id=conv.id,
                role=MessageRole.USER,
                content=question,
                citations=[],
                created_at=t,
            ),
            Message(
                conversation_id=conv.id,
                role=MessageRole.ASSISTANT,
                content="Answer [1]." if found else "I couldn't find…",
                citations=citations,
                found=found,
                grounded=grounded if found else False,
                feedback=feedback,
                feedback_comment=comment,
                latency_ms=latency,
                created_at=t + dt.timedelta(microseconds=1),
            ),
        ]
    )
    db.commit()


def _users(db):
    return {u.email: u for u in db.scalars(select(User))}


def test_insights_metrics(client, db, register_and_login, login_as):
    admin = register_and_login("admin@x.com")
    login_as("viewer", "v@x.com")
    u = _users(db)
    _exchange(
        db, u["admin@x.com"], "How much annual leave?", feedback=1, latency=400, cites=("d1", "d2")
    )
    _exchange(
        db,
        u["v@x.com"],
        "Expense limit for meals?",
        feedback=-1,
        comment="Wrong amount",
        latency=800,
        cites=("d1",),
    )
    _exchange(db, u["v@x.com"], "Stock option vesting?", found=False, latency=100)
    _exchange(db, u["admin@x.com"], "stock option vesting", found=False, latency=200)
    _exchange(db, u["admin@x.com"], "Parking policy?", grounded=False, latency=300, cites=())

    d = client.get(INSIGHTS, headers=admin).json()
    assert d["questions"] == 5 and d["answered"] == 3 and d["unanswered"] == 2
    assert d["answer_rate"] == 0.6
    assert d["grounded_rate"] == pytest.approx(2 / 3, abs=1e-3)
    assert (d["helpful"], d["not_helpful"], d["satisfaction"]) == (1, 1, 0.5)
    assert d["avg_latency_ms"] == 360 and d["p95_latency_ms"] == 800
    assert d["active_askers"] == 2
    # Repeated unanswered question is grouped (case/punctuation-insensitive) and ranked first.
    assert d["knowledge_gaps"][0]["times_asked"] == 2
    assert "vesting" in d["knowledge_gaps"][0]["question"].lower()
    assert d["negative_feedback"][0]["comment"] == "Wrong amount"
    assert d["top_documents"][0] == {"document_id": "d1", "document_name": "d1.pdf", "citations": 2}
    assert sum(p["questions"] for p in d["per_day"]) == 5
    assert "email" not in str(d)  # anonymised: no askers' identities


def test_insights_window_excludes_old_activity(client, db, register_and_login):
    admin = register_and_login("admin@x.com")
    _exchange(
        db,
        _users(db)["admin@x.com"],
        "Old question",
        at=dt.datetime.now(dt.UTC) - dt.timedelta(days=60),
    )
    assert client.get(INSIGHTS, params={"days": 30}, headers=admin).json()["questions"] == 0
    assert client.get(INSIGHTS, params={"days": 90}, headers=admin).json()["questions"] == 1


def test_insights_empty_workspace(client, register_and_login):
    d = client.get(INSIGHTS, headers=register_and_login()).json()
    assert d["questions"] == 0 and d["answer_rate"] is None and d["avg_latency_ms"] is None


@pytest.mark.parametrize(("role", "status"), [("viewer", 403), ("member", 403), ("manager", 200)])
def test_insights_permission(client, register_and_login, login_as, role, status):
    register_and_login("admin@x.com")
    assert client.get(INSIGHTS, headers=login_as(role, f"{role}@x.com")).status_code == status


# ---------- audit log ----------


def test_audit_records_key_actions(client, db, register_and_login, login_as, make_kb):
    admin = register_and_login("admin@x.com")
    kb = make_kb(admin, name="Policies")
    client.patch(f"/api/v1/knowledge-bases/{kb['id']}", json={"name": "HR Policies"}, headers=admin)
    doc = client.post(
        f"/api/v1/knowledge-bases/{kb['id']}/documents",
        files={"file": ("a.txt", b"Leave policy.", "text/plain")},
        headers=admin,
    ).json()
    client.delete(f"/api/v1/documents/{doc['id']}", headers=admin)
    login_as("viewer", "v@x.com")
    vid = str(db.scalar(select(User.id).where(User.email == "v@x.com")))
    client.patch(f"/api/v1/admin/users/{vid}", json={"role": "member"}, headers=admin)
    client.patch(f"/api/v1/admin/users/{vid}", json={"is_active": False}, headers=admin)
    client.post("/api/v1/auth/login", json={"email": "admin@x.com", "password": "WrongPass1"})
    client.delete(f"/api/v1/knowledge-bases/{kb['id']}", headers=admin)

    page = client.get(AUDIT, params={"limit": 200}, headers=admin).json()
    actions = [e["action"] for e in page["events"]]
    for expected in [
        "auth.register",
        "auth.login",
        "auth.login_failed",
        "kb.create",
        "kb.update",
        "document.upload",
        "document.delete",
        "user.role_change",
        "user.deactivate",
        "kb.delete",
    ]:
        assert expected in actions, expected
    by_action = {e["action"]: e for e in page["events"]}
    assert by_action["kb.update"]["summary"] == "Renamed “Policies” to “HR Policies”"
    assert by_action["user.role_change"]["details"] == {"old": "viewer", "new": "member"}
    assert by_action["auth.login_failed"]["actor_email"] == "admin@x.com"
    assert "ip" in by_action["auth.login_failed"]["details"]
    assert page["events"][0]["action"] == "kb.delete"  # newest first
    assert "kb.delete" in page["actions"]


def test_audit_filters_and_pagination(client, register_and_login, make_kb):
    admin = register_and_login("admin@x.com")
    for i in range(3):
        make_kb(admin, name=f"KB {i}")
    only = client.get(AUDIT, params={"action": "kb.create"}, headers=admin).json()["events"]
    assert len(only) == 3 and {e["action"] for e in only} == {"kb.create"}
    first = client.get(AUDIT, params={"action": "kb.create", "limit": 2}, headers=admin).json()
    assert len(first["events"]) == 2 and first["next_before"]
    rest = client.get(
        AUDIT,
        params={"action": "kb.create", "limit": 2, "before": first["next_before"]},
        headers=admin,
    ).json()
    assert len(rest["events"]) == 1 and rest["next_before"] is None
    assert client.get(AUDIT, params={"actor": "nobody@"}, headers=admin).json()["events"] == []


@pytest.mark.parametrize("role", ["viewer", "member", "manager"])
def test_audit_is_admin_only(client, register_and_login, login_as, role):
    register_and_login("admin@x.com")
    assert client.get(AUDIT, headers=login_as(role, f"{role}@x.com")).status_code == 403


def test_audit_survives_actor_deletion(db, register_and_login, client):
    register_and_login("admin@x.com")
    from app.models import AuditEvent

    user = db.scalar(select(User).where(User.email == "admin@x.com"))
    db.delete(user)
    db.commit()
    events = list(db.scalars(select(AuditEvent)))
    assert events and all(e.actor_id is None for e in events)
    assert any(e.actor_email == "admin@x.com" for e in events)
