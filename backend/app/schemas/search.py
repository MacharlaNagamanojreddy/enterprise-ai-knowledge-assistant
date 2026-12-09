import uuid

from pydantic import BaseModel, Field, field_validator


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    knowledge_base_ids: list[uuid.UUID] | None = Field(
        default=None, max_length=50, description="Limit to these knowledge bases; omit for all"
    )
    top_k: int | None = Field(default=None, ge=1, le=50)

    @field_validator("query")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Query cannot be blank")
        return v


class SearchResult(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_name: str
    knowledge_base_id: uuid.UUID
    chunk_index: int
    content: str
    page_start: int | None
    page_end: int | None
    score: float
    match: list[str] = []


class SearchResponse(BaseModel):
    query: str
    results: list[SearchResult]
