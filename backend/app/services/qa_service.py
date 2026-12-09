from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import ServiceUnavailableError
from app.models.user import User
from app.rag.embeddings import EmbeddingError, EmbeddingProvider
from app.rag.llm import ChatMessage, LLMError, LLMProvider
from app.rag.pipeline import RAGAnswer, RAGPipeline
from app.rag.retrieval import Retriever
from app.services.knowledge_base_service import KnowledgeBaseService
from app.services.storage import FileStorage


class QAService:
    def __init__(
        self,
        db: Session,
        storage: FileStorage,
        settings: Settings,
        embedder: EmbeddingProvider,
        llm: LLMProvider,
    ):
        self.kbs = KnowledgeBaseService(db, storage)
        self.pipeline = RAGPipeline(
            Retriever(db, embedder, settings.retrieval_keyword_slack), llm, settings
        )

    def ask(
        self,
        question: str,
        user: User,
        knowledge_base_ids: list | None = None,
        top_k: int | None = None,
        history: list[ChatMessage] | None = None,
    ) -> RAGAnswer:
        if knowledge_base_ids is not None:
            for kb_id in dict.fromkeys(knowledge_base_ids):
                self.kbs.get_kb(kb_id)
        try:
            return self.pipeline.answer(
                question,
                knowledge_base_ids=knowledge_base_ids,
                top_k=top_k,
                history=history,
            )
        except (EmbeddingError, LLMError) as exc:
            raise ServiceUnavailableError(str(exc)) from exc
