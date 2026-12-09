import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, File, Response, UploadFile, status

from app.api.deps import (
    ContentViewer,
    DocumentProcessorDep,
    DocumentServiceDep,
    KnowledgeBaseManager,
    KnowledgeBaseServiceDep,
    Uploader,
)
from app.models.document import DocumentStatus
from app.schemas.document import DocumentRead
from app.schemas.knowledge_base import KnowledgeBaseCreate, KnowledgeBaseRead, KnowledgeBaseUpdate

router = APIRouter(prefix="/knowledge-bases", tags=["knowledge bases"])


@router.get("", response_model=list[KnowledgeBaseRead])
def list_knowledge_bases(_: ContentViewer, svc: KnowledgeBaseServiceDep):
    """All workspace knowledge bases with document counts. Any role."""
    return svc.list()


@router.post("", response_model=KnowledgeBaseRead, status_code=status.HTTP_201_CREATED)
def create_knowledge_base(
    data: KnowledgeBaseCreate, user: KnowledgeBaseManager, svc: KnowledgeBaseServiceDep
):
    """Create a knowledge base. Manager or Admin."""
    return svc.create(data, user)


@router.get("/{kb_id}", response_model=KnowledgeBaseRead)
def get_knowledge_base(kb_id: uuid.UUID, _: ContentViewer, svc: KnowledgeBaseServiceDep):
    return svc.get(kb_id)


@router.patch("/{kb_id}", response_model=KnowledgeBaseRead)
def update_knowledge_base(
    kb_id: uuid.UUID,
    data: KnowledgeBaseUpdate,
    user: KnowledgeBaseManager,
    svc: KnowledgeBaseServiceDep,
):
    """Rename or change the description. Manager or Admin."""
    return svc.update(kb_id, data, user)


@router.delete("/{kb_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_knowledge_base(
    kb_id: uuid.UUID, user: KnowledgeBaseManager, svc: KnowledgeBaseServiceDep
):
    """Delete with all documents, chunks and files. Manager or Admin."""
    svc.delete(kb_id, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{kb_id}/documents", response_model=list[DocumentRead])
def list_kb_documents(
    kb_id: uuid.UUID,
    _: ContentViewer,
    svc: DocumentServiceDep,
    status_filter: DocumentStatus | None = None,
):
    return svc.list(kb_id=kb_id, status=status_filter)


@router.post("/{kb_id}/documents", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
def upload_document(
    kb_id: uuid.UUID,
    user: Uploader,
    svc: DocumentServiceDep,
    processor: DocumentProcessorDep,
    background: BackgroundTasks,
    file: Annotated[UploadFile, File()],
):
    """Upload a PDF, DOCX or TXT file. Member or above.

    Returns immediately with status `pending`; extraction, chunking and embedding run in
    the background. Poll `GET /documents/{id}` for `ready` or `failed`.
    """
    doc = svc.upload(kb_id, file.filename, file.file, user)
    background.add_task(processor.process, doc.id)
    return doc
