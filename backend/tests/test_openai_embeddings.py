"""OpenAI provider tests with the HTTP client mocked: batching, ordering, errors."""

from types import SimpleNamespace

import httpx
import openai
import pytest

from app.rag.embeddings import EmbeddingError, OpenAIEmbeddingProvider


class _FakeEmbeddings:
    def __init__(self, dims, error=None):
        self.dims, self.error, self.requests = dims, error, []

    def create(self, model, input, dimensions):
        self.requests.append({"model": model, "input": input, "dimensions": dimensions})
        if self.error:
            raise self.error
        # Return out of order to verify the provider re-sorts by index.
        items = [
            SimpleNamespace(index=i, embedding=[float(i)] * self.dims) for i in range(len(input))
        ]
        return SimpleNamespace(data=list(reversed(items)))


def _provider(dims=4, batch=2, error=None):
    p = OpenAIEmbeddingProvider("sk-test", "text-embedding-3-small", dims, batch)
    fake = _FakeEmbeddings(dims, error)
    p._client = SimpleNamespace(embeddings=fake)
    return p, fake


def test_batches_and_preserves_order():
    p, fake = _provider(batch=2)
    vectors = p.embed_documents(["a", "b", "c"])
    assert [r["input"] for r in fake.requests] == [["a", "b"], ["c"]]
    assert fake.requests[0]["dimensions"] == 4
    assert [v[0] for v in vectors] == [0.0, 1.0, 0.0]


def test_empty_input_makes_no_request():
    p, fake = _provider()
    assert p.embed_documents([]) == []
    assert fake.requests == []


def test_dimension_mismatch_detected():
    p, fake = _provider(dims=4)
    fake.dims = 3
    with pytest.raises(EmbeddingError, match="dimensions"):
        p.embed_query("x")


@pytest.mark.parametrize(
    ("exc_cls", "message"),
    [
        (openai.AuthenticationError, "API key"),
        (openai.RateLimitError, "rate limit"),
        (openai.InternalServerError, "request failed"),
    ],
)
def test_provider_errors_mapped_to_safe_messages(exc_cls, message):
    response = httpx.Response(400, request=httpx.Request("POST", "https://api.openai.com"))
    p, _ = _provider(error=exc_cls("boom", response=response, body=None))
    with pytest.raises(EmbeddingError, match=message):
        p.embed_documents(["x"])
