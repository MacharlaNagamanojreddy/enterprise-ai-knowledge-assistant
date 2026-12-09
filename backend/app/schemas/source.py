from pydantic import BaseModel

from app.schemas.document import DocumentRead


class SourceChunk(BaseModel):
    chunk_index: int
    content: str
    page_start: int | None
    page_end: int | None


class SourceView(BaseModel):
    document: DocumentRead
    focus_index: int
    chunks: list[SourceChunk]  # the cited chunk plus neighbours, in order
    total_chunks: int
