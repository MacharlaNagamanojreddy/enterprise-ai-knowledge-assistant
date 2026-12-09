"""Pipeline logic with a stub retriever and a scripted LLM: no database, no network."""

import uuid

import pytest

from app.core.config import Settings
from app.rag.llm import ChatMessage
from app.rag.pipeline import NOT_FOUND_ANSWER, RAGPipeline
from app.rag.prompts import NO_ANSWER_SENTINEL
from app.rag.retrieval import RetrievedChunk
from tests.fakes import FakeLLM


class StubRetriever:
    def __init__(self, hits):
        self.hits = hits
        self.calls = []

    def search(self, query, **kwargs):
        self.calls.append((query, kwargs))
        return self.hits


def _hit(content, name="handbook.pdf"):
    return RetrievedChunk(uuid.uuid4(), uuid.uuid4(), name, uuid.uuid4(), 0, content, 1, 1, 0.82)


@pytest.fixture
def settings():
    return Settings(retrieval_top_k=4, retrieval_min_score=0.3, llm_context_max_tokens=1000)


def test_grounded_answer_with_verified_citations(settings):
    hits = [_hit("Annual leave is 25 days."), _hit("Sick leave is 10 days.", "sick.pdf")]
    llm = FakeLLM(lambda m: "Annual leave is 25 days [1]; sick leave is 10 days [2].")
    result = RAGPipeline(StubRetriever(hits), llm, settings).answer("Leave?")
    assert result.found and result.grounded
    assert result.answer == "Annual leave is 25 days [1]; sick leave is 10 days [2]."
    assert [c.document_name for c in result.citations] == ["handbook.pdf", "sick.pdf"]
    assert result.model == "fake-llm"
    assert result.sources_considered == 2


def test_no_hits_returns_not_found_without_calling_llm(settings):
    llm = FakeLLM()
    result = RAGPipeline(StubRetriever([]), llm, settings).answer("Anything?")
    assert result.answer == NOT_FOUND_ANSWER
    assert not result.found and not result.grounded and result.citations == []
    assert llm.calls == []


def test_model_sentinel_becomes_not_found(settings):
    llm = FakeLLM(lambda m: NO_ANSWER_SENTINEL)
    result = RAGPipeline(StubRetriever([_hit("Unrelated text.")]), llm, settings).answer("Q")
    assert result.answer == NOT_FOUND_ANSWER
    assert not result.found and result.citations == []
    assert len(llm.calls) == 1


def test_answer_without_valid_citations_is_flagged_ungrounded(settings):
    llm = FakeLLM(lambda m: "Leave is 25 days [9].")
    result = RAGPipeline(StubRetriever([_hit("Leave is 25 days.")]), llm, settings).answer("Q")
    assert result.found and not result.grounded
    assert result.answer == "Leave is 25 days."  # invented [9] removed
    assert result.citations == []


def test_settings_and_scope_passed_to_retriever(settings):
    retriever = StubRetriever([])
    kb = uuid.uuid4()
    RAGPipeline(retriever, FakeLLM(), settings).answer("Q", knowledge_base_ids=[kb])
    _, kwargs = retriever.calls[0]
    assert kwargs == {"knowledge_base_ids": [kb], "top_k": 4, "min_score": 0.3}


def test_prompt_contains_sources_and_history(settings):
    llm = FakeLLM()
    history = [ChatMessage("user", "Prev"), ChatMessage("assistant", "Prev answer")]
    RAGPipeline(StubRetriever([_hit("Leave is 25 days.")]), llm, settings).answer(
        "Leave?", history=history
    )
    messages = llm.calls[0]
    assert [m.role for m in messages] == ["system", "user", "assistant", "user"]
    assert "Leave is 25 days." in messages[-1].content


def test_llm_errors_propagate(settings):
    from app.rag.llm import LLMError

    llm = FakeLLM()
    llm.fail_with = LLMError("Language model request failed")
    with pytest.raises(LLMError):
        RAGPipeline(StubRetriever([_hit("x")]), llm, settings).answer("Q")
