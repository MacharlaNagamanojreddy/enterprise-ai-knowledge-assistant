"""Document ingestion pipeline: extract -> clean -> chunk -> embed -> store.

Runs after the upload response is sent (FastAPI background task) in its own database
session. Every outcome ends in a terminal status: `ready` with chunks, or `failed`
with a message that is safe to show the user. Re-processing replaces earlier chunks.
"""

import logging
import uuid
from collections.abc import Callable

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.chunk import DocumentChunk
from app.models.document import Document, DocumentStatus
from app.rag.chunking import chunk_pages
from app.rag.embeddings import EmbeddingError, EmbeddingProvider, get_embedding_provider
from app.rag.extraction import ExtractionError, extract_text
from app.services.storage import FileStorage

logger = logging.getLogger(__name__)

UNEXPECTED_ERROR = "Unexpected error while processing the document"
NO_TEXT_ERROR = "No extractable text found. Scanned or image-only PDFs need OCR."


class DocumentProcessor:
    def __init__(
        self,
        session_factory: Callable[[], Session],
        storage: FileStorage,
        settings: Settings,
        embedder_factory: Callable[[Settings], EmbeddingProvider] = get_embedding_provider,
    ):
        self.session_factory = session_factory
        self.storage = storage
        self.settings = settings
        self.embedder_factory = embedder_factory

    def process(self, document_id: uuid.UUID) -> None:
        with self.session_factory() as db:
            doc = db.get(Document, document_id)
            if doc is None:  # deleted before processing started
                return
            doc.status = DocumentStatus.PROCESSING
            doc.error_message = None
            db.commit()

            try:
                count = self._ingest(db, doc)
            except (ExtractionError, EmbeddingError) as exc:
                logger.warning("Processing failed for document %s: %s", document_id, exc)
                self._mark_failed(db, document_id, str(exc))
                return
            except Exception:
                logger.exception("Unexpected failure processing document %s", document_id)
                self._mark_failed(db, document_id, UNEXPECTED_ERROR)
                return
            logger.info("Document %s ready with %d chunks", document_id, count)

    def _ingest(self, db: Session, doc: Document) -> int:
        pages = extract_text(self.storage.path_for(doc.storage_path))
        chunks = chunk_pages(
            pages, self.settings.chunk_size_tokens, self.settings.chunk_overlap_tokens
        )
        if not chunks:
            raise ExtractionError(NO_TEXT_ERROR)

        # Embed before touching stored chunks, so a provider failure changes nothing.
        vectors = self.embedder_factory(self.settings).embed_documents([c.content for c in chunks])
        if len(vectors) != len(chunks):
            raise EmbeddingError("Embedding provider returned the wrong number of vectors")

        db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
        db.add_all(
            DocumentChunk(
                document_id=doc.id,
                knowledge_base_id=doc.knowledge_base_id,
                owner_id=doc.owner_id,
                chunk_index=chunk.index,
                content=chunk.content,
                token_count=chunk.token_count,
                embedding=vector,
                chunk_metadata=chunk.metadata,
            )
            for chunk, vector in zip(chunks, vectors, strict=True)
        )
        doc.status = DocumentStatus.READY
        doc.chunk_count = len(chunks)
        db.commit()
        return len(chunks)

    def _mark_failed(self, db: Session, document_id: uuid.UUID, message: str) -> None:
        db.rollback()
        doc = db.get(Document, document_id)
        if doc is None:  # deleted while processing; nothing to record
            return
        db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document_id))
        doc.status = DocumentStatus.FAILED
        doc.error_message = message[:500]
        doc.chunk_count = 0
        db.commit()
