import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.conversation import Conversation, Message
from app.models.knowledge_base import KnowledgeBase


class ConversationRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_owned(self, conv_id: uuid.UUID, owner_id: uuid.UUID) -> Conversation | None:
        return self.db.scalar(
            select(Conversation).where(
                Conversation.id == conv_id, Conversation.owner_id == owner_id
            )
        )

    def list_with_stats(self, owner_id: uuid.UUID, limit: int | None = None):
        """Rows of (conversation, kb_name, message_count, last_message_content)."""
        counts = (
            select(Message.conversation_id, func.count(Message.id).label("n"))
            .group_by(Message.conversation_id)
            .subquery()
        )
        last = (
            select(Message.conversation_id, Message.content)
            .distinct(Message.conversation_id)
            .order_by(Message.conversation_id, Message.created_at.desc())
        )
        if self.db.get_bind().dialect.name != "postgresql":
            # DISTINCT ON is PostgreSQL-only; fall back to a max(created_at) join.
            latest = (
                select(Message.conversation_id, func.max(Message.created_at).label("ts"))
                .group_by(Message.conversation_id)
                .subquery()
            )
            last = select(Message.conversation_id, Message.content).join(
                latest,
                (latest.c.conversation_id == Message.conversation_id)
                & (latest.c.ts == Message.created_at),
            )
        last = last.subquery()
        stmt = (
            select(Conversation, KnowledgeBase.name, func.coalesce(counts.c.n, 0), last.c.content)
            .outerjoin(KnowledgeBase, KnowledgeBase.id == Conversation.knowledge_base_id)
            .outerjoin(counts, counts.c.conversation_id == Conversation.id)
            .outerjoin(last, last.c.conversation_id == Conversation.id)
            .where(Conversation.owner_id == owner_id)
            .order_by(Conversation.updated_at.desc(), Conversation.id)
        )
        if limit:
            stmt = stmt.limit(limit)
        return self.db.execute(stmt).all()

    def messages(self, conv_id: uuid.UUID, limit: int | None = None) -> list[Message]:
        stmt = select(Message).where(Message.conversation_id == conv_id)
        if limit:
            stmt = stmt.order_by(Message.created_at.desc(), Message.id.desc()).limit(limit)
            return list(reversed(list(self.db.scalars(stmt))))
        return list(self.db.scalars(stmt.order_by(Message.created_at, Message.id)))

    def count(self, owner_id: uuid.UUID) -> int:
        return (
            self.db.scalar(
                select(func.count(Conversation.id)).where(Conversation.owner_id == owner_id)
            )
            or 0
        )
