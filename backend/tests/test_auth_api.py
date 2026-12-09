import pytest
from sqlalchemy import select

from app.models import User

REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"


def _register(client, **overrides):
    body = {"email": "Alice@Example.com", "password": "Password123", "full_name": " Alice "}
    body.update(overrides)
    return client.post(REGISTER, json=body)


def test_register_creates_user_and_hides_password(client, db):
    res = _register(client)
    assert res.status_code == 201
    body = res.json()
    assert body["email"] == "alice@example.com"
    assert body["full_name"] == "Alice"
    assert "password" not in body and "hashed_password" not in body
    stored = db.scalar(select(User))
    assert stored.hashed_password != "Password123"


def test_duplicate_email_is_case_insensitive(client):
    assert _register(client).status_code == 201
    res = _register(client, email="ALICE@example.com")
    assert res.status_code == 409


@pytest.mark.parametrize(
    "overrides",
    [
        {"password": "short1"},
        {"password": "onlyletters"},
        {"password": "12345678"},
        {"password": "a1" * 40},  # > 72 bytes
        {"email": "not-an-email"},
        {"full_name": "   "},
    ],
)
def test_register_validation(client, overrides):
    assert _register(client, **overrides).status_code == 422


def test_login_returns_token_and_user(client):
    _register(client)
    res = client.post(LOGIN, json={"email": "alice@example.com", "password": "Password123"})
    assert res.status_code == 200
    body = res.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 900
    assert body["user"]["email"] == "alice@example.com"


def test_login_errors_do_not_reveal_which_field_was_wrong(client):
    _register(client)
    wrong_pw = client.post(LOGIN, json={"email": "alice@example.com", "password": "Nope12345"})
    unknown = client.post(LOGIN, json={"email": "bob@example.com", "password": "Password123"})
    assert wrong_pw.status_code == unknown.status_code == 401
    assert wrong_pw.json() == unknown.json()


def test_me_requires_token(client):
    res = client.get(ME)
    assert res.status_code == 401
    assert res.headers["www-authenticate"] == "Bearer"


def test_me_returns_current_user(client, register_and_login):
    headers = register_and_login()
    res = client.get(ME, headers=headers)
    assert res.status_code == 200
    assert res.json()["email"] == "alice@example.com"


def test_tampered_token_rejected(client, register_and_login):
    headers = register_and_login()
    headers["Authorization"] = headers["Authorization"][:-2] + "xx"
    assert client.get(ME, headers=headers).status_code == 401


def test_token_for_deleted_user_rejected(client, db, register_and_login):
    headers = register_and_login()
    db.delete(db.scalar(select(User)))
    db.commit()
    assert client.get(ME, headers=headers).status_code == 401


def test_inactive_user_cannot_login_or_use_token(client, db, register_and_login):
    headers = register_and_login()
    user = db.scalar(select(User))
    user.is_active = False
    db.commit()
    assert client.get(ME, headers=headers).status_code == 403
    res = client.post(LOGIN, json={"email": "alice@example.com", "password": "Password123"})
    assert res.status_code == 403


def test_each_token_resolves_to_its_own_user(client, register_and_login):
    a = register_and_login("a@example.com")
    b = register_and_login("b@example.com")
    assert client.get(ME, headers=a).json()["email"] == "a@example.com"
    assert client.get(ME, headers=b).json()["email"] == "b@example.com"
