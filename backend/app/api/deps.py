"""Shared FastAPI dependency aliases."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError, PermissionDeniedError, ServiceUnavailableError
from app.core.permissions import Permission, has_permission
from app.core.rate_limit import LoginRateLimiter, login_limiter
from app.db.session import SessionLocal, get_db
from app.models.user import User
from app.rag.embeddings import EmbeddingError, EmbeddingProvider, get_embedding_provider
from app.rag.llm import LLMError, LLMProvider, get_llm_provider
from app.services.auth_service import AuthService
from app.services.conversation_service import ConversationService
from app.services.dashboard_service import DashboardService
from app.services.document_processing import DocumentProcessor
from app.services.document_service import DocumentService
from app.services.knowledge_base_service import KnowledgeBaseService
from app.services.qa_service import QAService
from app.services.search_service import SearchService
from app.services.storage import FileStorage, LocalFileStorage

SettingsDep = Annotated[Settings, Depends(get_settings)]
DbSession = Annotated[Session, Depends(get_db)]

_bearer = HTTPBearer(auto_error=False, description="JWT access token from /auth/login")


def get_auth_service(db: DbSession, settings: SettingsDep) -> AuthService:
    return AuthService(db, settings)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def get_current_user(
    auth: AuthServiceDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Not authenticated")
    return auth.resolve_token(credentials.credentials)


CurrentUser = Annotated[User, Depends(get_current_user)]


def require(permission: Permission):
    """Route dependency: the current user's role must grant `permission` (else 403)."""

    def checker(user: CurrentUser) -> User:
        if not has_permission(user.role, permission):
            raise PermissionDeniedError(f"Your role ({user.role.value}) does not allow this action")
        return user

    return checker


def _requires(permission: Permission):
    return Annotated[User, Depends(require(permission))]


ContentViewer = _requires(Permission.VIEW_CONTENT)
ChatUser = _requires(Permission.CHAT)
Uploader = _requires(Permission.UPLOAD_DOCUMENTS)
KnowledgeBaseManager = _requires(Permission.MANAGE_KNOWLEDGE_BASES)
UserAdmin = _requires(Permission.MANAGE_USERS)
InsightsViewer = _requires(Permission.VIEW_INSIGHTS)


def get_storage(settings: SettingsDep) -> FileStorage:
    return LocalFileStorage(settings.upload_dir)


StorageDep = Annotated[FileStorage, Depends(get_storage)]


def get_kb_service(db: DbSession, storage: StorageDep) -> KnowledgeBaseService:
    return KnowledgeBaseService(db, storage)


def get_document_service(
    db: DbSession, storage: StorageDep, settings: SettingsDep
) -> DocumentService:
    return DocumentService(db, storage, settings)


KnowledgeBaseServiceDep = Annotated[KnowledgeBaseService, Depends(get_kb_service)]
DocumentServiceDep = Annotated[DocumentService, Depends(get_document_service)]


def get_document_processor(storage: StorageDep, settings: SettingsDep) -> DocumentProcessor:
    # Background work outlives the request, so it gets its own sessions, not the request's.
    return DocumentProcessor(SessionLocal, storage, settings)


DocumentProcessorDep = Annotated[DocumentProcessor, Depends(get_document_processor)]


def get_embedder(settings: SettingsDep) -> EmbeddingProvider:
    try:
        return get_embedding_provider(settings)
    except EmbeddingError as exc:
        raise ServiceUnavailableError(str(exc)) from exc


EmbedderDep = Annotated[EmbeddingProvider, Depends(get_embedder)]


def get_search_service(
    db: DbSession, storage: StorageDep, settings: SettingsDep, embedder: EmbedderDep
) -> SearchService:
    return SearchService(db, storage, settings, embedder)


SearchServiceDep = Annotated[SearchService, Depends(get_search_service)]


def get_llm(settings: SettingsDep) -> LLMProvider:
    try:
        return get_llm_provider(settings)
    except LLMError as exc:
        raise ServiceUnavailableError(str(exc)) from exc


LLMDep = Annotated[LLMProvider, Depends(get_llm)]


def get_qa_service(
    db: DbSession, storage: StorageDep, settings: SettingsDep, embedder: EmbedderDep, llm: LLMDep
) -> QAService:
    return QAService(db, storage, settings, embedder, llm)


QAServiceDep = Annotated[QAService, Depends(get_qa_service)]


def get_embedder_factory(settings: SettingsDep):
    """Deferred provider creation: only endpoints that call the AI need it configured."""
    return lambda: get_embedder(settings)


def get_llm_factory(settings: SettingsDep):
    return lambda: get_llm(settings)


def get_session_factory():
    """Sessions for work that outlives the request (streaming responses)."""
    return SessionLocal


def get_conversation_service(
    db: DbSession,
    storage: StorageDep,
    settings: SettingsDep,
    embedder_factory: Annotated[object, Depends(get_embedder_factory)],
    llm_factory: Annotated[object, Depends(get_llm_factory)],
    session_factory: Annotated[object, Depends(get_session_factory)],
) -> ConversationService:
    return ConversationService(
        db, storage, settings, embedder_factory, llm_factory, session_factory
    )


ConversationServiceDep = Annotated[ConversationService, Depends(get_conversation_service)]


def get_dashboard_service(db: DbSession, conversations: ConversationServiceDep) -> DashboardService:
    return DashboardService(db, conversations)


DashboardServiceDep = Annotated[DashboardService, Depends(get_dashboard_service)]


def get_rate_limiter() -> LoginRateLimiter:
    return login_limiter


RateLimiterDep = Annotated[LoginRateLimiter, Depends(get_rate_limiter)]
