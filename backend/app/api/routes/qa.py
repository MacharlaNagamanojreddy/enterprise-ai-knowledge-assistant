from dataclasses import asdict

from fastapi import APIRouter

from app.api.deps import ChatUser, QAServiceDep
from app.schemas.qa import AskRequest, AskResponse, CitationRead

router = APIRouter(prefix="/ask", tags=["question answering"])


@router.post("", response_model=AskResponse)
def ask(data: AskRequest, user: ChatUser, svc: QAServiceDep):
    """Answer a question from the user's documents, with verified source citations.

    Stateless single question; conversations with history are under /conversations.
    """
    result = svc.ask(data.question, user, data.knowledge_base_ids, data.top_k)
    return AskResponse(
        answer=result.answer,
        citations=[CitationRead(**asdict(c)) for c in result.citations],
        grounded=result.grounded,
        found=result.found,
        model=result.model,
    )
