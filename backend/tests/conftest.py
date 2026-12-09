"""Test fixtures.

Tests run against an in-memory SQLite database so they need no running services.
The schema comes from the same SQLAlchemy models the migration mirrors; PostgreSQL-only
behaviour (pgvector search, HNSW) is covered by integration tests in later milestones.
"""

import uuid
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (register all tables)
from app.api.deps import (
    get_document_processor,
    get_embedder,
    get_embedder_factory,
    get_llm,
    get_llm_factory,
    get_rate_limiter,
    get_session_factory,
)
from app.core.config import Settings, get_settings
from app.core.rate_limit import LoginRateLimiter
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.services.document_processing import DocumentProcessor
from app.services.storage import LocalFileStorage
from tests.fakes import FakeEmbeddingProvider, FakeLLM


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        environment="test",
        jwt_secret_key="test-secret-key-that-is-long-enough-for-hs256",
        access_token_expire_minutes=15,
        upload_dir=str(tmp_path / "uploads"),
        max_upload_size_mb=1,
    )


@pytest.fixture
def engine():
    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(eng, "connect")
    def _enable_fks(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine) -> Generator[Session, None, None]:
    session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def embedder() -> FakeEmbeddingProvider:
    return FakeEmbeddingProvider()


@pytest.fixture
def llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
def processor(engine, settings, embedder) -> DocumentProcessor:
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    return DocumentProcessor(
        factory, LocalFileStorage(settings.upload_dir), settings, lambda _s: embedder
    )


@pytest.fixture
def client(
    db: Session,
    settings: Settings,
    processor: DocumentProcessor,
    embedder: FakeEmbeddingProvider,
    llm: FakeLLM,
) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_document_processor] = lambda: processor
    app.dependency_overrides[get_embedder] = lambda: embedder
    app.dependency_overrides[get_llm] = lambda: llm
    app.dependency_overrides[get_embedder_factory] = lambda: (lambda: embedder)
    app.dependency_overrides[get_llm_factory] = lambda: (lambda: llm)
    test_sessions = sessionmaker(bind=db.get_bind(), autoflush=False, expire_on_commit=False)
    app.dependency_overrides[get_session_factory] = lambda: test_sessions
    limiter = LoginRateLimiter()  # fresh per test: no attempts leak between tests
    app.dependency_overrides[get_rate_limiter] = lambda: limiter
    return TestClient(app)


@pytest.fixture
def register_and_login(client):
    """Create a user and return auth headers."""

    def _do(email: str = "alice@example.com", password: str = "Password123") -> dict[str, str]:
        client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password, "full_name": "Test User"},
        )
        res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert res.status_code == 200, res.text
        return {"Authorization": f"Bearer {res.json()['access_token']}"}

    return _do


@pytest.fixture
def login_as(client, db, register_and_login):
    """Register a user, set their role directly, and return auth headers.

    The very first account in a fresh database is bootstrapped as admin, so call
    `register_and_login()` first when a test also needs an admin."""
    from sqlalchemy import select

    from app.core.permissions import Role
    from app.models import User

    def _do(role: str, email: str | None = None) -> dict[str, str]:
        email = email or f"{role}-{uuid.uuid4().hex[:12]}@example.com"
        headers = register_and_login(email)
        user = db.scalar(select(User).where(User.email == email))
        user.role = Role(role)
        db.commit()
        return headers

    return _do


@pytest.fixture
def make_kb(client):
    def _do(headers: dict[str, str], name: str = "HR Policies", description: str | None = None):
        res = client.post(
            "/api/v1/knowledge-bases",
            json={"name": name, "description": description},
            headers=headers,
        )
        assert res.status_code == 201, res.text
        return res.json()

    return _do
