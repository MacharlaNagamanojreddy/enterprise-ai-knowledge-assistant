"""Conversations: CRUD plus sending a message through the RAG pipeline with history."""

import json
import logging
import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import asdict
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import NotFoundError, ServiceUnavailableError
from app.models.conversation import Conversation, Message, MessageRole
from app.models.user import User
from app.rag.embeddings import EmbeddingError
from app.rag.llm import ChatMessage, LLMError
from app.rag.pipeline import RAGAnswer, RAGPipeline
from app.rag.retrieval import Retriever
from app.repositories.conversation_repository import ConversationRepository
from app.schemas.conversation import (
    ConversationCreate,
    ConversationDetail,
    ConversationRead,
    MessageRead,
    SendMessageResponse,
)
from app.services.knowledge_base_service import KnowledgeBaseService
from app.services.storage import FileStorage

logger = logging.getLogger(__name__)

DEFAULT_TITLE = "New conversation"
HISTORY_MESSAGES = 6  # last 3 exchanges are sent to the LLM for follow-up questions
PREVIEW_CHARS = 120


def _title_from(question: str) -> str:
    """Full question as the title (column limit 200); the UI truncates visually."""
    return " ".join(question.split())[:200]


def _preview(text: str | None) -> str | None:
    if not text:
        return None
    text = " ".join(text.split())
    return text if len(text) <= PREVIEW_CHARS else text[: PREVIEW_CHARS - 1] + "…"


class ConversationService:
    def __init__(
        self,
        db: Session,
        storage: FileStorage,
        settings: Settings,
        embedder_factory=None,
        llm_factory=None,
        session_factory: Callable[[], Session] | None = None,
    ):
        self.db = db
        self.storage = storage
        self._session_factory = session_factory
        self.settings = settings
        self.repo = ConversationRepository(db)
        self.kbs = KnowledgeBaseService(db, storage)
        # Providers are created lazily so listing/renaming works without AI configured.
        self._embedder_factory = embedder_factory
        self._llm_factory = llm_factory

    # ----- reads -----

    def _read(self, conv: Conversation, kb_name=None, count=0, last=None) -> ConversationRead:
        r = ConversationRead.model_validate(conv)
        r.knowledge_base_name, r.message_count = kb_name, int(count)
        r.last_message_preview = _preview(last)
        return r

    def list(self, user: User, limit: int | None = None) -> list[ConversationRead]:
        return [self._read(*row) for row in self.repo.list_with_stats(user.id, limit)]

    def get_owned(self, conv_id: uuid.UUID, user: User) -> Conversation:
        conv = self.repo.get_owned(conv_id, user.id)
        if conv is None:
            raise NotFoundError("Conversation not found")
        return conv

    def _summary(self, conv: Conversation, user: User) -> ConversationRead:
        for row in self.repo.list_with_stats(user.id):
            if row[0].id == conv.id:
                return self._read(*row)
        return self._read(conv)

    def get(self, conv_id: uuid.UUID, user: User) -> ConversationDetail:
        conv = self.get_owned(conv_id, user)
        summary = self._summary(conv, user)
        messages = [MessageRead.model_validate(m) for m in self.repo.messages(conv.id)]
        return ConversationDetail(**summary.model_dump(), messages=messages)

    # ----- writes -----

    def create(self, data: ConversationCreate, user: User) -> ConversationRead:
        if data.knowledge_base_id:
            self.kbs.get_kb(data.knowledge_base_id)
        conv = Conversation(
            owner_id=user.id,
            knowledge_base_id=data.knowledge_base_id,
            title=data.title or DEFAULT_TITLE,
        )
        self.db.add(conv)
        self.db.commit()
        self.db.refresh(conv)
        return self._summary(conv, user)

    def rename(self, conv_id: uuid.UUID, title: str, user: User) -> ConversationRead:
        conv = self.get_owned(conv_id, user)
        conv.title = title
        self.db.commit()
        self.db.refresh(conv)
        return self._summary(conv, user)

    def delete(self, conv_id: uuid.UUID, user: User) -> None:
        self.db.delete(self.get_owned(conv_id, user))
        self.db.commit()

    # ----- asking questions -----

    def _pipeline(self, db: Session) -> RAGPipeline:
        return RAGPipeline(
            Retriever(db, self._embedder_factory(), self.settings.retrieval_keyword_slack),
            self._llm_factory(),
            self.settings,
        )

    def _context(self, conv: Conversation, db: Session | None = None):
        repo = ConversationRepository(db) if db is not None else self.repo
        history = [
            ChatMessage(m.role.value, m.content)
            for m in repo.messages(conv.id, limit=HISTORY_MESSAGES)
        ]
        kb_scope = [conv.knowledge_base_id] if conv.knowledge_base_id else None
        return history, kb_scope

    def _persist(
        self,
        db: Session,
        conv: Conversation,
        content: str,
        result: RAGAnswer,
        latency_ms: int,
        first_turn: bool,
    ) -> tuple[Message, Message]:
        now = datetime.now(UTC)
        user_msg = Message(
            conversation_id=conv.id, role=MessageRole.USER, content=content, created_at=now
        )
        citations = [
            {**asdict(c), "document_id": str(c.document_id), "chunk_id": str(c.chunk_id)}
            for c in result.citations
        ]
        assistant_msg = Message(
            conversation_id=conv.id,
            role=MessageRole.ASSISTANT,
            content=result.answer,
            citations=citations,
            found=result.found,
            grounded=result.grounded,
            latency_ms=latency_ms,
            model=result.model,
            # Strictly after the question so ordering is stable even with coarse clocks.
            created_at=now.replace(microsecond=min(now.microsecond + 1, 999_999)),
        )
        if conv.title == DEFAULT_TITLE and first_turn:
            conv.title = _title_from(content)
        conv.updated_at = now
        db.add_all([user_msg, assistant_msg])
        db.commit()
        db.refresh(user_msg)
        db.refresh(assistant_msg)
        return user_msg, assistant_msg

    def send(self, conv_id: uuid.UUID, content: str, user: User) -> SendMessageResponse:
        conv = self.get_owned(conv_id, user)
        history, kb_scope = self._context(conv)
        started = time.perf_counter()
        try:
            result = self._pipeline(self.db).answer(
                content, knowledge_base_ids=kb_scope, history=history
            )
        except (EmbeddingError, LLMError) as exc:
            # Nothing is stored, so the user can simply retry.
            raise ServiceUnavailableError(str(exc)) from exc
        latency = int((time.perf_counter() - started) * 1000)
        user_msg, assistant_msg = self._persist(
            self.db, conv, content, result, latency, first_turn=not history
        )
        return self._response(conv, user, user_msg, assistant_msg, result)

    def _response(self, conv, user, user_msg, assistant_msg, result) -> SendMessageResponse:
        return SendMessageResponse(
            conversation=self._summary(conv, user),
            user_message=MessageRead.model_validate(user_msg),
            assistant_message=MessageRead.model_validate(assistant_msg),
            grounded=result.grounded,
            found=result.found,
        )

    def stream(self, conv_id: uuid.UUID, content: str, user: User) -> Iterator[str]:
        """Server-sent events: `token` deltas, then `done` with the saved messages, or
        `error`. Ownership is checked before streaming starts (404 as a normal response).
        The generator uses its own session because it outlives the request's session.
        Nothing is stored unless the answer completes, so a stopped stream leaves no trace."""
        self.get_owned(conv_id, user)
        user_id = user.id

        def events() -> Iterator[str]:
            with self._session_factory() as db:
                conv = ConversationRepository(db).get_owned(conv_id, user_id)
                owner = db.get(User, user_id)
                history, kb_scope = self._context(conv, db)
                started = time.perf_counter()
                try:
                    for event in self._pipeline(db).stream(
                        content, knowledge_base_ids=kb_scope, history=history
                    ):
                        if event.kind == "token":
                            yield _sse("token", {"text": event.text})
                            continue
                        latency = int((time.perf_counter() - started) * 1000)
                        user_msg, assistant_msg = self._persist(
                            db, conv, content, event.answer, latency, first_turn=not history
                        )
                        summary_service = ConversationService(db, self.storage, self.settings)
                        response = summary_service._response(
                            conv, owner, user_msg, assistant_msg, event.answer
                        )
                        yield _sse("done", response.model_dump(mode="json"))
                except (EmbeddingError, LLMError) as exc:
                    db.rollback()
                    yield _sse("error", {"detail": str(exc)})
                except Exception:
                    db.rollback()
                    logger.exception("Streaming answer failed")
                    yield _sse("error", {"detail": "Something went wrong while answering"})

        return events()

    # ----- feedback -----

    def set_feedback(
        self, message_id: uuid.UUID, value: int | None, comment: str | None, user: User
    ) -> MessageRead:
        msg = self.db.get(Message, message_id)
        if msg is None or msg.role != MessageRole.ASSISTANT:
            raise NotFoundError("Answer not found")
        self.get_owned(msg.conversation_id, user)  # 404 if it isn't the user's conversation
        msg.feedback = value
        msg.feedback_comment = comment if value == -1 else None
        self.db.commit()
        self.db.refresh(msg)
        return MessageRead.model_validate(msg)


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"
