"""Import every model so Base.metadata is complete (used by Alembic and tests)."""

from app.models.audit import AuditEvent
from app.models.chunk import DocumentChunk
from app.models.conversation import Conversation, Message, MessageRole
from app.models.document import Document, DocumentStatus
from app.models.knowledge_base import KnowledgeBase
from app.models.user import User

__all__ = [
    "AuditEvent",
    "Conversation",
    "Document",
    "DocumentChunk",
    "DocumentStatus",
    "KnowledgeBase",
    "Message",
    "MessageRole",
    "User",
]
