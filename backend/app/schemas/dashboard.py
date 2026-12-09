import datetime as dt

from pydantic import BaseModel

from app.schemas.conversation import ConversationRead
from app.schemas.document import DocumentRead


class DocumentStatusCounts(BaseModel):
    pending: int = 0
    processing: int = 0
    ready: int = 0
    failed: int = 0


class DailyCount(BaseModel):
    date: dt.date
    count: int


class DashboardStats(BaseModel):
    total_documents: int
    total_knowledge_bases: int
    total_conversations: int  # the current user's own conversations
    total_chunks: int
    total_users: int | None  # admins only
    documents_by_status: DocumentStatusCounts
    documents_by_type: dict[str, int]
    uploads_last_14_days: list[DailyCount]
    recent_documents: list[DocumentRead]
    recent_conversations: list[ConversationRead]


class SystemInfo(BaseModel):
    """Non-secret configuration, for the Settings page."""

    ai_configured: bool
    llm_provider: str
    llm_model: str
    embedding_model: str
    embedding_dimensions: int
    api_base_host: str
    max_upload_size_mb: int
    allowed_file_types: list[str]
    chunk_size_tokens: int
    chunk_overlap_tokens: int
    retrieval_top_k: int
    retrieval_min_score: float
