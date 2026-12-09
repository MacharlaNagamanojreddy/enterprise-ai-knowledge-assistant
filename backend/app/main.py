"""FastAPI application factory."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.docs import API_DESCRIPTION, TAGS_METADATA, install_docs
from app.api.router import api_router
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.logging import configure_logging

STATIC_DIR = Path(__file__).parent / "static"


async def app_error_handler(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)
    headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
    if exc.status_code == 429:
        headers = {"Retry-After": str(getattr(exc, "retry_after", 60))}
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=headers)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.debug)

    openapi_url = f"{settings.api_v1_prefix}/openapi.json"
    app = FastAPI(
        title="Lumen · Enterprise AI Knowledge Assistant",
        version="1.0.0",
        description=API_DESCRIPTION,
        openapi_tags=TAGS_METADATA,
        docs_url=None,  # served by install_docs with the Lumen theme
        redoc_url="/redoc",
        openapi_url=openapi_url,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_exception_handler(AppError, app_error_handler)
    app.include_router(api_router, prefix=settings.api_v1_prefix)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    install_docs(app, openapi_url)
    return app


app = create_app()
