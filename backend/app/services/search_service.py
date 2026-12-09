from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import ServiceUnavailableError
from app.models.user import User
from app.rag.embeddings import EmbeddingError, EmbeddingProvider
from app.rag.retrieval import RetrievedChunk, Retriever
from app.services.knowledge_base_service import KnowledgeBaseService
from app.services.storage import FileStorage


class SearchService:
    def __init__(
        self, db: Session, storage: FileStorage, settings: Settings, embedder: EmbeddingProvider
    ):
        self.settings = settings
        self.kbs = KnowledgeBaseService(db, storage)
        self.retriever = Retriever(db, embedder, self.settings.retrieval_keyword_slack)

    def search(
        self,
        query: str,
        user: User,
        knowledge_base_ids: list | None = None,
        top_k: int | None = None,
    ) -> list[RetrievedChunk]:
        if knowledge_base_ids is not None:
            for kb_id in dict.fromkeys(knowledge_base_ids):
                self.kbs.get_kb(kb_id)  # 404 for an unknown knowledge base
        try:
            return self.retriever.search(
                query,
                knowledge_base_ids=knowledge_base_ids,
                top_k=top_k or self.settings.retrieval_top_k,
                min_score=self.settings.retrieval_min_score,
            )
        except EmbeddingError as exc:
            raise ServiceUnavailableError(str(exc)) from exc
