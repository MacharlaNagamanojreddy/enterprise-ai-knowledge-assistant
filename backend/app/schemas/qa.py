import uuid

from pydantic import BaseModel, Field, field_validator


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    knowledge_base_ids: list[uuid.UUID] | None = Field(default=None, max_length=50)
    top_k: int | None = Field(default=None, ge=1, le=20)

    @field_validator("question")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Question cannot be blank")
        return v


class CitationRead(BaseModel):
    number: int
    document_id: uuid.UUID
    document_name: str
    chunk_id: uuid.UUID
    chunk_index: int
    page_start: int | None
    page_end: int | None
    excerpt: str
    score: float


class AskResponse(BaseModel):
    answer: str
    citations: list[CitationRead]
    grounded: bool = Field(description="At least one verified citation supports the answer")
    found: bool = Field(description="False when the documents contain nothing relevant")
    model: str | None
