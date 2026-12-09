import datetime as dt
from collections import Counter
from urllib.parse import urlparse

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.permissions import Permission, has_permission
from app.models.chunk import DocumentChunk
from app.models.document import Document
from app.models.knowledge_base import KnowledgeBase
from app.models.user import User
from app.repositories.document_repository import DocumentRepository
from app.schemas.dashboard import DailyCount, DashboardStats, DocumentStatusCounts, SystemInfo
from app.schemas.document import DocumentRead
from app.services.conversation_service import ConversationService
from app.services.upload_validation import ALLOWED_TYPES

ACTIVITY_DAYS = 14


class DashboardService:
    """Workspace-wide content stats plus the current user's own conversations."""

    def __init__(self, db: Session, conversations: ConversationService):
        self.db = db
        self.conversations = conversations

    def _count(self, column) -> int:
        return self.db.scalar(select(func.count(column))) or 0

    def stats(self, user: User) -> DashboardStats:
        by_status = dict(
            self.db.execute(
                select(Document.status, func.count(Document.id)).group_by(Document.status)
            ).all()
        )
        types = Counter(
            name.rsplit(".", 1)[-1].upper() for name in self.db.scalars(select(Document.filename))
        )
        since = dt.datetime.now(dt.UTC) - dt.timedelta(days=ACTIVITY_DAYS - 1)
        per_day = Counter(
            ts.date()
            for ts in self.db.scalars(
                select(Document.created_at).where(
                    Document.created_at >= since.replace(hour=0, minute=0, second=0)
                )
            )
        )
        today = dt.datetime.now(dt.UTC).date()
        days = [today - dt.timedelta(days=i) for i in range(ACTIVITY_DAYS - 1, -1, -1)]
        recent_docs = DocumentRepository(self.db).list(limit=5)
        return DashboardStats(
            total_documents=sum(by_status.values()),
            total_knowledge_bases=self._count(KnowledgeBase.id),
            total_conversations=self.conversations.repo.count(user.id),
            total_chunks=self._count(DocumentChunk.id),
            total_users=(
                (self.db.scalar(select(func.count(User.id)).where(User.is_active.is_(True))) or 0)
                if has_permission(user.role, Permission.MANAGE_USERS)
                else None
            ),
            documents_by_status=DocumentStatusCounts(**{s.value: n for s, n in by_status.items()}),
            documents_by_type={k: types.get(k, 0) for k in ("PDF", "DOCX", "TXT")},
            uploads_last_14_days=[DailyCount(date=d, count=per_day.get(d, 0)) for d in days],
            recent_documents=[DocumentRead.model_validate(d) for d in recent_docs],
            recent_conversations=self.conversations.list(user, limit=5),
        )


def system_info(settings: Settings) -> SystemInfo:
    host = urlparse(settings.openai_base_url).hostname if settings.openai_base_url else None
    return SystemInfo(
        ai_configured=bool(settings.openai_api_key),
        llm_provider=settings.llm_provider,
        llm_model=settings.llm_model,
        embedding_model=settings.embedding_model,
        embedding_dimensions=settings.embedding_dimensions,
        api_base_host=host or "api.openai.com",
        max_upload_size_mb=settings.max_upload_size_mb,
        allowed_file_types=[e.lstrip(".").upper() for e in ALLOWED_TYPES],
        chunk_size_tokens=settings.chunk_size_tokens,
        chunk_overlap_tokens=settings.chunk_overlap_tokens,
        retrieval_top_k=settings.retrieval_top_k,
        retrieval_min_score=settings.retrieval_min_score,
    )
