"""Search endpoint behaviour that needs no vector operations (runs on SQLite)."""

import pytest

from app.api.deps import get_embedder
from app.core.exceptions import ServiceUnavailableError


def test_requires_auth(client):
    assert client.post("/api/v1/search", json={"query": "x"}).status_code == 401


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"query": ""},
        {"query": "   "},
        {"query": "x" * 2001},
        {"query": "x", "top_k": 0},
        {"query": "x", "top_k": 51},
        {"query": "x", "knowledge_base_ids": ["not-a-uuid"]},
    ],
)
def test_validation(client, register_and_login, body):
    h = register_and_login()
    assert client.post("/api/v1/search", json=body, headers=h).status_code == 422


def test_unknown_knowledge_base_is_404(client, register_and_login):
    h = register_and_login()
    body = {"query": "x", "knowledge_base_ids": ["00000000-0000-0000-0000-000000000000"]}
    assert client.post("/api/v1/search", json=body, headers=h).status_code == 404


def test_unconfigured_embedder_returns_503(client, register_and_login):
    h = register_and_login()

    def unavailable():
        raise ServiceUnavailableError(
            "Embedding provider is not configured (OPENAI_API_KEY is empty)"
        )

    client.app.dependency_overrides[get_embedder] = unavailable
    res = client.post("/api/v1/search", json={"query": "leave"}, headers=h)
    assert res.status_code == 503
    assert "not configured" in res.json()["detail"]
