from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.db.session import get_db


def test_health_returns_ok(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["app"]


def test_readiness_reports_db_unavailable(client):
    class BrokenSession:
        def execute(self, *_):
            raise OperationalError("SELECT 1", {}, Exception("down"))

    client.app.dependency_overrides[get_db] = lambda: BrokenSession()
    res = client.get("/api/v1/health/ready")
    assert res.status_code == 503
    assert res.json() == {"status": "degraded", "database": "unavailable"}


def test_readiness_ok_when_db_responds(client):
    class OkSession:
        def execute(self, *_):
            return None

    client.app.dependency_overrides[get_db] = lambda: OkSession()
    res = client.get("/api/v1/health/ready")
    assert res.status_code == 200
    assert res.json()["database"] == "ok"


def test_cors_origins_parsed_from_comma_string():
    s = Settings(cors_origins="http://a.com, http://b.com")
    assert s.cors_origins == ["http://a.com", "http://b.com"]


def test_default_secret_rejected_in_production():
    import pytest

    with pytest.raises(ValueError):
        Settings(environment="production", jwt_secret_key="change-me")


def test_themed_docs_page_and_static_assets(client):
    page = client.get("/docs")
    assert page.status_code == 200
    assert "/static/swagger-theme.css" in page.text and "lumen-bar" in page.text
    assert client.get("/static/swagger-theme.css").status_code == 200
    assert client.get("/", follow_redirects=False).headers["location"] == "/docs"
    spec = client.get("/api/v1/openapi.json").json()
    assert {t["name"] for t in spec["tags"]} >= {"administration", "knowledge bases"}
