import uuid

from fastapi import APIRouter, Response, status
from fastapi.responses import StreamingResponse

from app.api.deps import ChatUser, ConversationServiceDep
from app.schemas.conversation import (
    ConversationCreate,
    ConversationDetail,
    ConversationRead,
    ConversationUpdate,
    FeedbackRequest,
    MessageRead,
    SendMessageRequest,
    SendMessageResponse,
)

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationRead])
def list_conversations(user: ChatUser, svc: ConversationServiceDep):
    return svc.list(user)


@router.post("", response_model=ConversationRead, status_code=status.HTTP_201_CREATED)
def create_conversation(data: ConversationCreate, user: ChatUser, svc: ConversationServiceDep):
    """Start a conversation, optionally scoped to one knowledge base."""
    return svc.create(data, user)


@router.get("/{conv_id}", response_model=ConversationDetail)
def get_conversation(conv_id: uuid.UUID, user: ChatUser, svc: ConversationServiceDep):
    return svc.get(conv_id, user)


@router.patch("/{conv_id}", response_model=ConversationRead)
def rename_conversation(
    conv_id: uuid.UUID, data: ConversationUpdate, user: ChatUser, svc: ConversationServiceDep
):
    return svc.rename(conv_id, data.title, user)


@router.delete("/{conv_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(conv_id: uuid.UUID, user: ChatUser, svc: ConversationServiceDep):
    svc.delete(conv_id, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{conv_id}/messages", response_model=SendMessageResponse)
def send_message(
    conv_id: uuid.UUID, data: SendMessageRequest, user: ChatUser, svc: ConversationServiceDep
):
    """Ask a question in a conversation. Recent turns are sent as history so follow-up
    questions work; the answer and its verified citations are stored."""
    return svc.send(conv_id, data.content, user)


@router.post("/{conv_id}/messages/stream")
def stream_message(
    conv_id: uuid.UUID, data: SendMessageRequest, user: ChatUser, svc: ConversationServiceDep
):
    """Like `POST /messages`, but streams the answer as server-sent events:
    `token` {text} while the model writes, then `done` with the saved messages and
    verified citations (use its text as final), or `error` {detail}."""
    return StreamingResponse(
        svc.stream(conv_id, data.content, user),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


messages_router = APIRouter(prefix="/messages", tags=["conversations"])


@messages_router.put("/{message_id}/feedback", response_model=MessageRead)
def set_feedback(
    message_id: uuid.UUID, data: FeedbackRequest, user: ChatUser, svc: ConversationServiceDep
):
    """Rate an answer (helpful / not helpful, optional comment). Feeds Insights."""
    return svc.set_feedback(message_id, data.value, data.comment, user)
