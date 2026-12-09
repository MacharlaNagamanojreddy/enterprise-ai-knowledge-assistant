"""Embedding providers.

The rest of the app depends only on `EmbeddingProvider`; the concrete provider is
chosen by EMBEDDING_PROVIDER. Unit tests inject a deterministic fake, so they make no
network calls. Adding another provider means one class and one line in the factory.
"""

from typing import Protocol

from app.core.config import Settings


class EmbeddingError(Exception):
    """Embedding generation failed. The message is safe to show users."""


class EmbeddingProvider(Protocol):
    dimensions: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class OpenAIEmbeddingProvider:
    def __init__(
        self,
        api_key: str,
        model: str,
        dimensions: int,
        batch_size: int,
        base_url: str | None = None,
    ):
        from openai import OpenAI

        self._client = OpenAI(api_key=api_key, base_url=base_url, max_retries=3, timeout=60)
        self.model = model
        self.dimensions = dimensions
        self.batch_size = batch_size

    def _embed(self, texts: list[str]) -> list[list[float]]:
        import openai

        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            try:
                res = self._client.embeddings.create(
                    model=self.model, input=batch, dimensions=self.dimensions
                )
            except openai.AuthenticationError as exc:
                raise EmbeddingError("Embedding provider rejected the API key") from exc
            except openai.RateLimitError as exc:
                raise EmbeddingError("Embedding provider rate limit or quota exceeded") from exc
            except openai.APIError as exc:
                raise EmbeddingError("Embedding provider request failed") from exc
            ordered = sorted(res.data, key=lambda d: d.index)
            vectors.extend(d.embedding for d in ordered)
        for v in vectors:
            if len(v) != self.dimensions:
                raise EmbeddingError(
                    f"Embedding has {len(v)} dimensions, expected {self.dimensions}"
                )
        return vectors

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts) if texts else []

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text])[0]


def get_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.embedding_provider == "openai":
        if not settings.openai_api_key:
            raise EmbeddingError("Embedding provider is not configured (OPENAI_API_KEY is empty)")
        return OpenAIEmbeddingProvider(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url or None,
            model=settings.embedding_model,
            dimensions=settings.embedding_dimensions,
            batch_size=settings.embedding_batch_size,
        )
    raise EmbeddingError(f"Unknown embedding provider: {settings.embedding_provider}")
