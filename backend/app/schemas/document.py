import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.document import DocumentStatus


class DocumentRead(BaseModel):
    """Public view of a document. The on-disk storage path is deliberately not exposed."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    knowledge_base_id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    status: DocumentStatus
    error_message: str | None
    chunk_count: int
    uploaded_by: str | None = None
    uploaded_by_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
