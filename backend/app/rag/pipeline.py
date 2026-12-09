"""Retrieval-augmented generation: retrieve -> prompt -> generate -> verify citations.

Honesty rules enforced in code, not only in the prompt:
- No relevant chunks: return the "not found" answer without calling the LLM.
- The model says the sources don't answer it: return the "not found" answer.
- Citations are verified against the sources actually sent; invented numbers are removed.
- An answer with no valid citation is returned with grounded=False so the UI can warn.

The same steps back both the blocking `answer()` and the token-streaming `stream()`.
"""

import logging
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field

from app.core.config import Settings
from app.rag.citations import Citation, extract_citations
from app.rag.llm import ChatMessage, LLMProvider
from app.rag.prompts import NO_ANSWER_SENTINEL, build_messages, select_sources
from app.rag.retrieval import RetrievedChunk, Retriever

logger = logging.getLogger(__name__)

NOT_FOUND_ANSWER = (
    "I couldn't find information about this in your documents. Try rephrasing the "
    "question, or check that the relevant document has been uploaded and finished processing."
)


@dataclass(frozen=True)
class RAGAnswer:
    answer: str
    citations: list[Citation] = field(default_factory=list)
    grounded: bool = False  # True when at least one verified citation supports the answer
    found: bool = False  # False when the documents had nothing relevant
    model: str | None = None
    sources_considered: int = 0


@dataclass(frozen=True)
class Prepared:
    sources: list[RetrievedChunk]
    messages: list[ChatMessage]


@dataclass(frozen=True)
class StreamEvent:
    kind: str  # "token" (text delta) or "done" (final verified answer)
    text: str = ""
    answer: RAGAnswer | None = None


class RAGPipeline:
    def __init__(self, retriever: Retriever, llm: LLMProvider, settings: Settings):
        self.retriever = retriever
        self.llm = llm
        self.settings = settings

    # ---------- steps ----------

    def prepare(
        self,
        question: str,
        *,
        knowledge_base_ids: list[uuid.UUID] | None = None,
        top_k: int | None = None,
        history: list[ChatMessage] | None = None,
    ) -> Prepared:
        hits = self.retriever.search(
            question,
            knowledge_base_ids=knowledge_base_ids,
            top_k=top_k or self.settings.retrieval_top_k,
            min_score=self.settings.retrieval_min_score,
        )
        if not hits:
            return Prepared(sources=[], messages=[])
        sources = select_sources(hits, self.settings.llm_context_max_tokens)
        return Prepared(sources=sources, messages=build_messages(question, sources, history))

    def finalize(
        self, raw_text: str, sources: list[RetrievedChunk], model: str | None
    ) -> RAGAnswer:
        if NO_ANSWER_SENTINEL in raw_text:
            return RAGAnswer(answer=NOT_FOUND_ANSWER, model=model, sources_considered=len(sources))
        text, citations = extract_citations(raw_text, sources)
        if not citations:
            logger.warning("LLM answer had no valid citations (model=%s)", model)
        return RAGAnswer(
            answer=text,
            citations=citations,
            grounded=bool(citations),
            found=True,
            model=model,
            sources_considered=len(sources),
        )

    # ---------- entry points ----------

    def answer(self, question: str, **kwargs) -> RAGAnswer:
        prepared = self.prepare(question, **kwargs)
        if not prepared.sources:
            return RAGAnswer(answer=NOT_FOUND_ANSWER)
        result = self.llm.generate(prepared.messages)
        return self.finalize(result.text, prepared.sources, result.model)

    def stream(self, question: str, **kwargs) -> Iterator[StreamEvent]:
        """Yield token events while the model writes, then one `done` event with the
        verified answer (which the client should use as the final text: invented
        citation markers are removed and a "no answer" reply is replaced)."""
        prepared = self.prepare(question, **kwargs)
        if not prepared.sources:
            yield StreamEvent("done", answer=RAGAnswer(answer=NOT_FOUND_ANSWER))
            return

        full, emitted = "", False
        for delta in self.llm.stream(prepared.messages):
            full += delta
            if emitted:
                yield StreamEvent("token", delta)
                continue
            head = full.lstrip()
            # Hold back output while it could still be the "no answer" sentinel, so the
            # sentinel is never shown to the user.
            if NO_ANSWER_SENTINEL.startswith(head) or head.startswith(NO_ANSWER_SENTINEL):
                continue
            emitted = True
            yield StreamEvent("token", full)
        yield StreamEvent(
            "done",
            answer=self.finalize(full.strip(), prepared.sources, getattr(self.llm, "model", None)),
        )
