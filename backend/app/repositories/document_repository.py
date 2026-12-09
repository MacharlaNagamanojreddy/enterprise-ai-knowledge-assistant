import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document import Document, DocumentStatus


class DocumentRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, doc_id: uuid.UUID) -> Document | None:
        return self.db.get(Document, doc_id)

    def list(
        self,
        knowledge_base_id: uuid.UUID | None = None,
        status: DocumentStatus | None = None,
        limit: int | None = None,
    ) -> list[Document]:
        stmt = select(Document)
        if knowledge_base_id is not None:
            stmt = stmt.where(Document.knowledge_base_id == knowledge_base_id)
        if status is not None:
            stmt = stmt.where(Document.status == status)
        stmt = stmt.order_by(Document.created_at.desc(), Document.id)
        if limit:
            stmt = stmt.limit(limit)
        return list(self.db.scalars(stmt))

    def add(self, doc: Document) -> Document:
        self.db.add(doc)
        self.db.flush()
        return doc

    def delete(self, doc: Document) -> None:
        self.db.delete(doc)
