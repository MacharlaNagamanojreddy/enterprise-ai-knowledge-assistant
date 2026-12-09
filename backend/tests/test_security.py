import uuid
from datetime import UTC, datetime, timedelta

import jwt

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_hash_is_salted_and_verifies():
    h1, h2 = hash_password("Password123"), hash_password("Password123")
    assert h1 != h2
    assert "Password123" not in h1
    assert verify_password("Password123", h1)
    assert not verify_password("wrong", h1)


def test_verify_handles_malformed_hash():
    assert verify_password("x", "not-a-bcrypt-hash") is False


def test_token_roundtrip(settings):
    uid = uuid.uuid4()
    token, expires_in = create_access_token(uid, settings)
    assert expires_in == 15 * 60
    assert decode_access_token(token, settings) == uid


def test_expired_token_rejected(settings):
    past = datetime.now(UTC) - timedelta(hours=2)
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "type": "access",
            "iat": past,
            "exp": past + timedelta(minutes=1),
        },
        settings.jwt_secret_key,
        algorithm="HS256",
    )
    assert decode_access_token(token, settings) is None


def test_token_signed_with_other_secret_rejected(settings):
    token, _ = create_access_token(uuid.uuid4(), settings)
    other = settings.model_copy(update={"jwt_secret_key": "a-completely-different-secret-value"})
    assert decode_access_token(token, other) is None


def test_non_access_token_type_rejected(settings):
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "type": "refresh",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        settings.jwt_secret_key,
        algorithm="HS256",
    )
    assert decode_access_token(token, settings) is None


def test_none_algorithm_rejected(settings):
    token = jwt.encode({"sub": str(uuid.uuid4()), "type": "access"}, key=None, algorithm="none")
    assert decode_access_token(token, settings) is None
