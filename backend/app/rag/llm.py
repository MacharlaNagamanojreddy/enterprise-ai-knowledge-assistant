"""Chat LLM providers.

The pipeline depends only on `LLMProvider`; LLM_PROVIDER picks the implementation.
Tests inject a scripted fake, so no network calls happen in the test suite.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal, Protocol

from app.core.config import Settings


class LLMError(Exception):
    """Generation failed. The message is safe to show users."""


@dataclass(frozen=True)
class ChatMessage:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class LLMResult:
    text: str
    model: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


class LLMProvider(Protocol):
    model: str

    def generate(self, messages: list[ChatMessage]) -> LLMResult: ...

    def stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        """Yield text deltas as the model produces them."""
        ...


class OpenAIChatProvider:
    def __init__(
        self,
        api_key: str,
        model: str,
        temperature: float,
        max_tokens: int,
        base_url: str | None = None,
    ):
        from openai import OpenAI

        self._client = OpenAI(api_key=api_key, base_url=base_url, max_retries=2, timeout=90)
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    def generate(self, messages: list[ChatMessage]) -> LLMResult:
        import openai

        try:
            res = self._client.chat.completions.create(
                model=self.model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
        except openai.AuthenticationError as exc:
            raise LLMError("Language model provider rejected the API key") from exc
        except openai.RateLimitError as exc:
            raise LLMError("Language model rate limit or quota exceeded") from exc
        except openai.APIError as exc:
            raise LLMError("Language model request failed") from exc

        choice = res.choices[0] if res.choices else None
        text = (choice.message.content or "").strip() if choice else ""
        if not text:
            raise LLMError("Language model returned an empty response")
        usage = getattr(res, "usage", None)
        return LLMResult(
            text=text,
            model=res.model,
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
        )

    def stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        import openai

        try:
            events = self._client.chat.completions.create(
                model=self.model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                stream=True,
            )
            for event in events:
                if event.choices and event.choices[0].delta and event.choices[0].delta.content:
                    yield event.choices[0].delta.content
        except openai.APIError as exc:
            raise _map_openai_error(exc) from exc


def _map_openai_error(exc: Exception) -> LLMError:
    import openai

    if isinstance(exc, openai.AuthenticationError):
        return LLMError("Language model provider rejected the API key")
    if isinstance(exc, openai.RateLimitError):
        return LLMError("Language model rate limit or quota exceeded")
    return LLMError("Language model request failed")


def get_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "openai":
        if not settings.openai_api_key:
            raise LLMError("Language model is not configured (OPENAI_API_KEY is empty)")
        return OpenAIChatProvider(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url or None,
            model=settings.llm_model,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_output_tokens,
        )
    raise LLMError(f"Unknown LLM provider: {settings.llm_provider}")
