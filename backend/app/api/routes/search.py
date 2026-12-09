from dataclasses import asdict

from fastapi import APIRouter

from app.api.deps import ChatUser, SearchServiceDep
from app.schemas.search import SearchRequest, SearchResponse, SearchResult

router = APIRouter(prefix="/search", tags=["search"])


@router.post("", response_model=SearchResponse)
def semantic_search(data: SearchRequest, user: ChatUser, svc: SearchServiceDep):
    """Return the chunks most similar to the query, from the user's ready documents only.

    This is the retrieval half of RAG, exposed on its own for debugging and demos.
    """
    hits = svc.search(data.query, user, data.knowledge_base_ids, data.top_k)
    return SearchResponse(query=data.query, results=[SearchResult(**asdict(h)) for h in hits])
