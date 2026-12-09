import logging
import uuid
from typing import BinaryIO

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import ConflictError, NotFoundError, PermissionDeniedError
from app.core.permissions import Permission, has_permission
from app.models.chunk import DocumentChunk
from app.models.document import Document, DocumentStatus
from app.models.user import User
from app.repositories.document_repository import DocumentRepository
from app.services import audit_service
from app.services.knowledge_base_service import KnowledgeBaseService
from app.services.storage import FileStorage
from app.services.upload_validation import validate_upload

logger = logging.getLogger(__name__)


def can_manage_document(user: User, doc: Document) -> bool:
    """Managers and admins manage any document; members only their own uploads."""
    if has_permission(user.role, Permission.MANAGE_ALL_DOCUMENTS):
        return True
    return has_permission(user.role, Permission.UPLOAD_DOCUMENTS) and doc.owner_id == user.id


class DocumentService:
    def __init__(self, db: Session, storage: FileStorage, settings: Settings):
        self.db = db
        self.storage = storage
        self.settings = settings
        self.repo = DocumentRepository(db)
        self.kbs = KnowledgeBaseService(db, storage)

    def upload(
        self, kb_id: uuid.UUID, filename: str | None, source: BinaryIO, user: User
    ) -> Document:
        kb = self.kbs.get_kb(kb_id)
        max_bytes = self.settings.max_upload_size_mb * 1024 * 1024
        upload = validate_upload(filename, source, max_bytes)

        doc_id = uuid.uuid4()
        key = f"{user.id}/{doc_id}{upload.extension}"
        try:
            self.storage.save(key, upload.file)
        finally:
            upload.file.close()

        try:
            doc = Document(
                id=doc_id,
                knowledge_base_id=kb.id,
                owner_id=user.id,  # the uploader
                filename=upload.filename,
                content_type=upload.content_type,
                size_bytes=upload.size_bytes,
                storage_path=key,
                status=DocumentStatus.PENDING,
            )
            self.repo.add(doc)
            kb.updated_at = func.now()  # surfaces the KB as recently active
            self.db.commit()
        except Exception:
            self.db.rollback()
            self.storage.delete(key)  # don't leave orphaned files behind
            raise
        self.db.refresh(doc)
        logger.info("Stored document %s (%s, %d bytes)", doc.id, doc.filename, doc.size_bytes)
        audit_service.record(
            self.db,
            user,
            "document.upload",
            f"Uploaded {doc.filename} to “{kb.name}”",
            target_type="document",
            target_id=doc.id,
            size_bytes=doc.size_bytes,
        )
        return doc

    def list(
        self, kb_id: uuid.UUID | None = None, status: DocumentStatus | None = None
    ) -> list[Document]:
        if kb_id is not None:
            self.kbs.get_kb(kb_id)
        return self.repo.list(kb_id, status)

    def get(self, doc_id: uuid.UUID) -> Document:
        doc = self.repo.get(doc_id)
        if doc is None:
            raise NotFoundError("Document not found")
        return doc

    def _get_manageable(self, doc_id: uuid.UUID, user: User) -> Document:
        doc = self.get(doc_id)
        if not can_manage_document(user, doc):
            raise PermissionDeniedError(
                "You can only manage documents you uploaded. Ask a manager for help."
            )
        return doc

    def delete(self, doc_id: uuid.UUID, user: User) -> None:
        doc = self._get_manageable(doc_id, user)
        key, name = doc.storage_path, doc.filename
        self.repo.delete(doc)
        self.db.commit()
        self.storage.delete(key)
        audit_service.record(
            self.db,
            user,
            "document.delete",
            f"Deleted {name}",
            target_type="document",
            target_id=doc_id,
        )

    def mark_for_reprocessing(self, doc_id: uuid.UUID, user: User) -> Document:
        doc = self._get_manageable(doc_id, user)
        if doc.status in (DocumentStatus.PENDING, DocumentStatus.PROCESSING):
            raise ConflictError("Document is already queued or being processed")
        doc.status = DocumentStatus.PENDING
        doc.error_message = None
        self.db.commit()
        self.db.refresh(doc)
        audit_service.record(
            self.db,
            user,
            "document.reprocess",
            f"Reprocessed {doc.filename}",
            target_type="document",
            target_id=doc.id,
        )
        return doc

    def source_view(self, doc_id: uuid.UUID, chunk_index: int, context: int = 1) -> dict:
        """The cited chunk with `context` neighbours on each side, for the source viewer."""
        doc = self.get(doc_id)
        rows = list(
            self.db.scalars(
                select(DocumentChunk)
                .where(
                    DocumentChunk.document_id == doc.id,
                    DocumentChunk.chunk_index.between(chunk_index - context, chunk_index + context),
                )
                .order_by(DocumentChunk.chunk_index)
            )
        )
        if not any(r.chunk_index == chunk_index for r in rows):
            raise NotFoundError("Passage not found. The document may have been reprocessed.")
        return {
            "document": doc,
            "focus_index": chunk_index,
            "chunks": [
                {
                    "chunk_index": r.chunk_index,
                    "content": r.content,
                    "page_start": (r.chunk_metadata or {}).get("page_start"),
                    "page_end": (r.chunk_metadata or {}).get("page_end"),
                }
                for r in rows
            ],
            "total_chunks": doc.chunk_count,
        }
