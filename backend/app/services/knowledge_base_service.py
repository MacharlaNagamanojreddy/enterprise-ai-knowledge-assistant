import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.knowledge_base import KnowledgeBase
from app.models.user import User
from app.repositories.knowledge_base_repository import KnowledgeBaseRepository
from app.schemas.knowledge_base import KnowledgeBaseCreate, KnowledgeBaseRead, KnowledgeBaseUpdate
from app.services import audit_service
from app.services.storage import FileStorage

DUPLICATE_NAME = "A knowledge base with this name already exists"


class KnowledgeBaseService:
    """Workspace knowledge bases. Who may create/change them is enforced at the route
    level by permission (Manager and above); every active user can read them."""

    def __init__(self, db: Session, storage: FileStorage):
        self.db = db
        self.storage = storage
        self.repo = KnowledgeBaseRepository(db)

    def _to_read(
        self, kb: KnowledgeBase, count: int | None = None, creator: str | None = None
    ) -> KnowledgeBaseRead:
        read = KnowledgeBaseRead.model_validate(kb)
        read.document_count = self.repo.count_documents(kb.id) if count is None else count
        read.created_by = creator if creator is not None else self.repo.creator_name(kb)
        return read

    def get_kb(self, kb_id: uuid.UUID) -> KnowledgeBase:
        kb = self.repo.get(kb_id)
        if kb is None:
            raise NotFoundError("Knowledge base not found")
        return kb

    def list(self) -> list[KnowledgeBaseRead]:
        return [self._to_read(kb, n, creator) for kb, n, creator in self.repo.list_with_counts()]

    def get(self, kb_id: uuid.UUID) -> KnowledgeBaseRead:
        return self._to_read(self.get_kb(kb_id))

    def create(self, data: KnowledgeBaseCreate, user: User) -> KnowledgeBaseRead:
        if self.repo.get_by_name(data.name):
            raise ConflictError(DUPLICATE_NAME)
        kb = KnowledgeBase(owner_id=user.id, name=data.name, description=data.description)
        self._commit(lambda: self.repo.add(kb))
        self.db.refresh(kb)
        audit_service.record(
            self.db,
            user,
            "kb.create",
            f"Created knowledge base “{kb.name}”",
            target_type="knowledge_base",
            target_id=kb.id,
        )
        return self._to_read(kb, 0, user.full_name)

    def update(
        self, kb_id: uuid.UUID, data: KnowledgeBaseUpdate, user: User | None = None
    ) -> KnowledgeBaseRead:
        kb = self.get_kb(kb_id)
        old_name = kb.name
        fields = data.model_fields_set
        if "name" in fields and data.name and data.name.lower() != kb.name.lower():
            if self.repo.get_by_name(data.name):
                raise ConflictError(DUPLICATE_NAME)
        if "name" in fields and data.name:
            kb.name = data.name
        if "description" in fields:
            kb.description = data.description
        self._commit(lambda: None)
        self.db.refresh(kb)
        change = (
            f"Renamed “{old_name}” to “{kb.name}”"
            if kb.name != old_name
            else f"Updated “{kb.name}”"
        )
        audit_service.record(
            self.db, user, "kb.update", change, target_type="knowledge_base", target_id=kb.id
        )
        return self._to_read(kb)

    def delete(self, kb_id: uuid.UUID, user: User | None = None) -> None:
        kb = self.get_kb(kb_id)
        name, doc_count = kb.name, self.repo.count_documents(kb.id)
        paths = self.repo.storage_paths(kb.id)
        self.repo.delete(kb)
        self.db.commit()  # documents and chunks go via ON DELETE CASCADE
        for path in paths:  # files only after the DB change is durable
            self.storage.delete(path)
        audit_service.record(
            self.db,
            user,
            "kb.delete",
            f"Deleted knowledge base “{name}”",
            target_type="knowledge_base",
            target_id=kb_id,
            documents=doc_count,
        )

    def _commit(self, action) -> None:
        try:
            action()
            self.db.commit()
        except IntegrityError as exc:  # race on the unique name index
            self.db.rollback()
            raise ConflictError(DUPLICATE_NAME) from exc
