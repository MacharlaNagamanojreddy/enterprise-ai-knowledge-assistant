from types import SimpleNamespace

import httpx
import openai
import pytest

from app.rag.llm import ChatMessage, LLMError, OpenAIChatProvider, get_llm_provider


def _provider(response=None, error=None):
    p = OpenAIChatProvider("sk-test", "gpt-4o-mini", 0.1, 500)
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        if error:
            raise error
        return response

    p._client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    return p, calls


def _response(text):
    return SimpleNamespace(
        model="gpt-4o-mini-2024",
        choices=[SimpleNamespace(message=SimpleNamespace(content=text))],
        usage=SimpleNamespace(prompt_tokens=120, completion_tokens=30),
    )


def test_request_and_result_mapping():
    p, calls = _provider(_response("  Answer [1].  "))
    result = p.generate([ChatMessage("system", "S"), ChatMessage("user", "U")])
    assert result.text == "Answer [1]."
    assert result.model == "gpt-4o-mini-2024"
    assert (result.prompt_tokens, result.completion_tokens) == (120, 30)
    assert calls[0]["messages"] == [
        {"role": "system", "content": "S"},
        {"role": "user", "content": "U"},
    ]
    assert calls[0]["temperature"] == 0.1 and calls[0]["max_tokens"] == 500


def test_empty_response_is_an_error():
    p, _ = _provider(_response("   "))
    with pytest.raises(LLMError, match="empty"):
        p.generate([ChatMessage("user", "U")])


@pytest.mark.parametrize(
    ("exc_cls", "message"),
    [
        (openai.AuthenticationError, "API key"),
        (openai.RateLimitError, "rate limit"),
        (openai.InternalServerError, "request failed"),
    ],
)
def test_errors_mapped(exc_cls, message):
    resp = httpx.Response(400, request=httpx.Request("POST", "https://api.openai.com"))
    p, _ = _provider(error=exc_cls("boom", response=resp, body=None))
    with pytest.raises(LLMError, match=message):
        p.generate([ChatMessage("user", "U")])


def test_factory_requires_key():
    from app.core.config import Settings

    with pytest.raises(LLMError, match="not configured"):
        get_llm_provider(Settings(openai_api_key=""))
