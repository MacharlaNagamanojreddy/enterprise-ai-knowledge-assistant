"""Branded API documentation: OpenAPI metadata and a themed Swagger UI page."""

from fastapi import FastAPI
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, RedirectResponse

API_DESCRIPTION = """
**Lumen** answers questions from your company's documents, with a verified source for every claim.

### Getting started
1. `POST /api/v1/auth/login` with your email and password, then copy `access_token`.
2. Click **Authorize** and paste the token. Requests are then sent as `Bearer <token>`.
3. Try `GET /api/v1/knowledge-bases`, then `POST /api/v1/ask` with a question.

### Roles
Access follows a cumulative hierarchy. Endpoints state the minimum role they need.

| Role | Adds |
|---|---|
| **Viewer** | Browse knowledge bases and documents · ask questions |
| **Member** | Upload documents · manage *own* uploads |
| **Manager** | Create, rename and delete knowledge bases · manage *any* document · view insights |
| **Admin** | Manage users and roles · audit log |

### Conventions
Errors return `{"detail": "..."}`. Validation errors return **422**, missing permissions
**403**, unknown resources **404**, and an unavailable AI provider **503**.
"""

TAGS_METADATA = [
    {"name": "health", "description": "Liveness and readiness probes. No auth."},
    {
        "name": "auth",
        "description": "Register, sign in and get the current user with role and permissions.",
    },
    {
        "name": "knowledge bases",
        "description": "Shared document collections. Read: any role · write: Manager+.",
    },
    {
        "name": "documents",
        "description": "Uploaded files and their ingestion status. Upload: Member+.",
    },
    {
        "name": "search",
        "description": "Semantic retrieval only. Useful to inspect what the model will see.",
    },
    {
        "name": "question answering",
        "description": "One-off grounded answers with verified citations.",
    },
    {
        "name": "conversations",
        "description": "Private multi-turn chats with history and stored citations.",
    },
    {
        "name": "dashboard",
        "description": "Workspace statistics and non-secret system configuration.",
    },
    {"name": "administration", "description": "Role hierarchy and user management. Admin only."},
    {
        "name": "insights & audit",
        "description": "Answer analytics and knowledge gaps (Manager+), audit trail (Admin).",
    },
]


def install_docs(app: FastAPI, openapi_url: str) -> None:
    """Serve a themed Swagger UI at /docs and redirect / to it."""

    @app.get("/docs", include_in_schema=False)
    def swagger_ui() -> HTMLResponse:
        page = get_swagger_ui_html(
            openapi_url=openapi_url,
            title="Lumen API",
            swagger_favicon_url="/static/favicon.svg",
            swagger_ui_parameters={
                "persistAuthorization": True,
                "displayRequestDuration": True,
                "docExpansion": "list",
                "defaultModelsExpandDepth": 0,
                "filter": True,
                "tryItOutEnabled": True,
                "syntaxHighlight.theme": "nord",
            },
        )
        html = (
            page.body.decode()
            .replace(
                "</head>",
                '<link rel="preconnect" href="https://fonts.googleapis.com">'
                '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700'
                '&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">'
                '<link rel="stylesheet" href="/static/swagger-theme.css"></head>',
            )
            .replace(
                "<body>",
                '<body><header class="lumen-bar"><div class="lumen-bar__inner">'
                '<span class="lumen-logo"><img src="/static/favicon.svg" alt="">Lumen</span>'
                '<span class="lumen-bar__tag">API reference</span>'
                '<nav><a href="http://localhost:5173" target="_blank" rel="noopener">Open app ↗</a>'
                f'<a href="{openapi_url}" target="_blank" rel="noopener">openapi.json</a></nav>'
                "</div></header>",
            )
        )
        return HTMLResponse(html)

    @app.get("/", include_in_schema=False)
    def root() -> RedirectResponse:
        return RedirectResponse("/docs")
