import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.knowledge_base import KnowledgeBase
from app.models.user import User


class KnowledgeBaseRepository:
    """Knowledge bases are shared across the workspace; access is governed by roles."""

    def __init__(self, db: Session):
        self.db = db

    def get(self, kb_id: uuid.UUID) -> KnowledgeBase | None:
        return self.db.get(KnowledgeBase, kb_id)

    def get_by_name(self, name: str) -> KnowledgeBase | None:
        return self.db.scalar(
            select(KnowledgeBase).where(func.lower(KnowledgeBase.name) == name.lower())
        )

    def list_with_counts(self) -> list[tuple[KnowledgeBase, int, str | None]]:
        counts = (
            select(Document.knowledge_base_id, func.count(Document.id).label("n"))
            .group_by(Document.knowledge_base_id)
            .subquery()
        )
        rows = self.db.execute(
            select(KnowledgeBase, func.coalesce(counts.c.n, 0), User.full_name)
            .outerjoin(counts, counts.c.knowledge_base_id == KnowledgeBase.id)
            .outerjoin(User, User.id == KnowledgeBase.owner_id)
            .order_by(KnowledgeBase.updated_at.desc(), KnowledgeBase.name)
        ).all()
        return [(kb, int(n), creator) for kb, n, creator in rows]

    def count_documents(self, kb_id: uuid.UUID) -> int:
        return (
            self.db.scalar(
                select(func.count(Document.id)).where(Document.knowledge_base_id == kb_id)
            )
            or 0
        )

    def creator_name(self, kb: KnowledgeBase) -> str | None:
        return self.db.scalar(select(User.full_name).where(User.id == kb.owner_id))

    def storage_paths(self, kb_id: uuid.UUID) -> list[str]:
        return list(
            self.db.scalars(
                select(Document.storage_path).where(Document.knowledge_base_id == kb_id)
            )
        )

    def add(self, kb: KnowledgeBase) -> KnowledgeBase:
        self.db.add(kb)
        self.db.flush()
        return kb

    def delete(self, kb: KnowledgeBase) -> None:
        self.db.delete(kb)
