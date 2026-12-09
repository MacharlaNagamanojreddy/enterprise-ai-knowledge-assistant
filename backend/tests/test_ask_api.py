"""/ask behaviour that needs no vector search (SQLite)."""

import pytest

from app.api.deps import get_llm
from app.core.exceptions import ServiceUnavailableError


def test_requires_auth(client):
    assert client.post("/api/v1/ask", json={"question": "x"}).status_code == 401


@pytest.mark.parametrize(
    "body", [{}, {"question": "  "}, {"question": "x" * 2001}, {"question": "x", "top_k": 21}]
)
def test_validation(client, register_and_login, body):
    assert client.post("/api/v1/ask", json=body, headers=register_and_login()).status_code == 422


def test_unknown_kb_404(client, register_and_login):
    body = {"question": "x", "knowledge_base_ids": ["00000000-0000-0000-0000-000000000000"]}
    assert client.post("/api/v1/ask", json=body, headers=register_and_login()).status_code == 404


def test_llm_not_configured_503(client, register_and_login):
    def unavailable():
        raise ServiceUnavailableError("Language model is not configured (OPENAI_API_KEY is empty)")

    client.app.dependency_overrides[get_llm] = unavailable
    res = client.post("/api/v1/ask", json={"question": "x"}, headers=register_and_login())
    assert res.status_code == 503 and "not configured" in res.json()["detail"]
