import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.conversation import MessageRole


def _strip(v: str | None) -> str | None:
    if v is None:
        return None
    v = " ".join(v.split())
    return v or None


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    knowledge_base_id: uuid.UUID | None = None

    _t = field_validator("title")(_strip)


class ConversationUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=200)

    @field_validator("title")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = _strip(v)
        if not v:
            raise ValueError("Title cannot be blank")
        return v


class ConversationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    knowledge_base_id: uuid.UUID | None
    knowledge_base_name: str | None = None
    message_count: int = 0
    last_message_preview: str | None = None
    created_at: datetime
    updated_at: datetime


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: MessageRole
    content: str
    citations: list[dict[str, Any]]
    found: bool | None = None
    grounded: bool | None = None
    feedback: int | None = None
    latency_ms: int | None = None
    created_at: datetime


class ConversationDetail(ConversationRead):
    messages: list[MessageRead] = []


class SendMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=2000)

    @field_validator("content")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Message cannot be blank")
        return v


class SendMessageResponse(BaseModel):
    conversation: ConversationRead
    user_message: MessageRead
    assistant_message: MessageRead
    grounded: bool
    found: bool


class FeedbackRequest(BaseModel):
    value: Literal[1, -1] | None = Field(description="1 = helpful, -1 = not helpful, null = clear")
    comment: str | None = Field(default=None, max_length=1000)
