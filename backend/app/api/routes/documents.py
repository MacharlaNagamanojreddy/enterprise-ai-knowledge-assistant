import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Query, Response, status

from app.api.deps import ContentViewer, DocumentProcessorDep, DocumentServiceDep, Uploader
from app.models.document import DocumentStatus
from app.schemas.document import DocumentRead
from app.schemas.source import SourceView

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=list[DocumentRead])
def list_documents(
    _: ContentViewer,
    svc: DocumentServiceDep,
    knowledge_base_id: uuid.UUID | None = None,
    status_filter: DocumentStatus | None = None,
):
    """All workspace documents, optionally filtered. Any role."""
    return svc.list(kb_id=knowledge_base_id, status=status_filter)


@router.get("/{doc_id}", response_model=DocumentRead)
def get_document(doc_id: uuid.UUID, _: ContentViewer, svc: DocumentServiceDep):
    return svc.get(doc_id)


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(doc_id: uuid.UUID, user: Uploader, svc: DocumentServiceDep):
    """Delete a document. Members: own uploads only. Managers and Admins: any."""
    svc.delete(doc_id, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{doc_id}/reprocess", response_model=DocumentRead, status_code=status.HTTP_202_ACCEPTED
)
def reprocess_document(
    doc_id: uuid.UUID,
    user: Uploader,
    svc: DocumentServiceDep,
    processor: DocumentProcessorDep,
    background: BackgroundTasks,
):
    """Run ingestion again. Members: own uploads only. Managers and Admins: any."""
    doc = svc.mark_for_reprocessing(doc_id, user)
    background.add_task(processor.process, doc.id)
    return doc


@router.get("/{doc_id}/chunks/{chunk_index}", response_model=SourceView)
def view_source(
    doc_id: uuid.UUID,
    chunk_index: int,
    _: ContentViewer,
    svc: DocumentServiceDep,
    context: Annotated[int, Query(ge=0, le=3)] = 1,
):
    """A cited passage with its neighbouring passages, for the in-app source viewer."""
    return svc.source_view(doc_id, chunk_index, context)
