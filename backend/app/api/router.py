from fastapi import APIRouter

from app.api.routes import (
    admin,
    auth,
    conversations,
    dashboard,
    documents,
    health,
    insights,
    knowledge_bases,
    qa,
    search,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(knowledge_bases.router)
api_router.include_router(documents.router)
api_router.include_router(search.router)
api_router.include_router(qa.router)
api_router.include_router(conversations.router)
api_router.include_router(dashboard.router)
api_router.include_router(admin.router)
api_router.include_router(conversations.messages_router)
api_router.include_router(insights.router)
