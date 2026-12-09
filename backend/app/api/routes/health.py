from fastapi import APIRouter, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import DbSession, SettingsDep
from app.schemas.health import HealthResponse, ReadinessResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(settings: SettingsDep) -> HealthResponse:
    """Liveness: the process is up. Does not touch external dependencies."""
    return HealthResponse(status="ok", app=settings.app_name, environment=settings.environment)


@router.get("/health/ready", response_model=ReadinessResponse)
def readiness(response: Response, db: DbSession) -> ReadinessResponse:
    """Readiness: verifies the database is reachable."""
    try:
        db.execute(text("SELECT 1"))
        return ReadinessResponse(status="ready", database="ok")
    except SQLAlchemyError:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadinessResponse(status="degraded", database="unavailable")
