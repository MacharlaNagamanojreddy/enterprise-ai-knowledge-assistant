# API reference

Generated from the OpenAPI schema by `backend/scripts/export_api_docs.py`. Do not edit by hand.
Interactive docs: http://localhost:8000/docs · Raw schema: [openapi.json](openapi.json)

Base path: `/api/v1`. 🔒 = requires `Authorization: Bearer <access_token>` from `/auth/login`.
Errors use `{"detail": "..."}`; validation errors return 422 with a list of field errors.
Another user's resources return **404** (not 403) so IDs don't reveal existence.

## Health

| Method | Path | Auth | Request | Success | Description |
|---|---|---|---|---|---|
| `GET` | `/api/v1/health` |  | — | 200 HealthResponse | Liveness: the process is up. Does not touch external dependencies. |
| `GET` | `/api/v1/health/ready` |  | — | 200 ReadinessResponse | Readiness: verifies the database is reachable. |

## Auth

| Method | Path | Auth | Request | Success | Description |
|---|---|---|---|---|---|
| `POST` | `/api/v1/auth/register` |  | RegisterRequest<br>`email`: string, `password`: string, `full_name`: string | 201 UserRead | Register |
| `POST` | `/api/v1/auth/login` |  | LoginRequest<br>`email`: string, `password`: string | 200 TokenResponse | Sign in. After 5 failed attempts for the same email and IP within 5 minutes, |
| `GET` | `/api/v1/auth/me` | 🔒 | — | 200 UserRead | Me |

## Knowledge Bases

| Method | Path | Auth | Request | Success | Description |
|---|---|---|---|---|---|
| `GET` | `/api/v1/knowledge-bases` | 🔒 | — | 200 KnowledgeBaseRead[] | All workspace knowledge bases with document counts. Any role. |
| `POST` | `/api/v1/knowledge-bases` | 🔒 | KnowledgeBaseCreate<br>`name`: string, `description`?: string | null | 201 KnowledgeBaseRead | Create a knowledge base. Manager or Admin. |
| `GET` | `/api/v1/knowledge-bases/{kb_id}` | 🔒 | — | 200 KnowledgeBaseRead | Get Knowledge Base |
| `PATCH` | `/api/v1/knowledge-bases/{kb_id}` | 🔒 | KnowledgeBaseUpdate<br>`name`?: string | null, `description`?: string | null | 200 KnowledgeBaseRead | Rename or change the description. Manager or Admin. |
| `DELETE` | `/api/v1/knowledge-bases/{kb_id}` | 🔒 | — | 204 — | Delete with all documents, chunks and files. Manager or Admin. |
| `GET` | `/api/v1/knowledge-bases/{kb_id}/documents` | 🔒 | — | 200 DocumentRead[] | List Kb Documents |
| `POST` | `/api/v1/knowledge-bases/{kb_id}/documents` | 🔒 | multipart: Body_upload_document_api_v1_knowledge_bases__kb_id__documents_post | 201 DocumentRead | Upload a PDF, DOCX or TXT file. Member or above. |

## Documents

| Method | Path | Auth | Request | Success | Description |
|---|---|---|---|---|---|
| `GET` | `/api/v1/documents` | 🔒 | — | 200 DocumentRead[] | All workspace documents, optionally filtered. Any role. |
| `GET` | `/api/v1/documents/{doc_id}` | 🔒 | — | 200 DocumentRead | Get Document |
| `DELETE` | `/api/v1/documents/{doc_id}` | 🔒 | — | 204 — | Delete a document. Members: own uploads only. Managers and Admins: any. |
| `POST` | `/api/v1/documents/{doc_id}/reprocess` | 🔒 | — | 202 DocumentRead | Run ingestion again. Members: own uploads only. Managers and Admins: any. |
| `GET` | `/api/v1/documents/{doc_id}/chunks/{chunk_index}` | 🔒 | — | 200 SourceView | A cited passage with its neighbouring passages, for the in-app source viewer. |

## Search

| Method | Path | Auth | Request | Success | Description |
|---|---|---|---|---|---|
| `POST` | `/api/v1/search` | 🔒 | SearchRequest<br>`query`: string, `knowledge_base_ids`?: array | null, `top_k`?: integer | null | 200 SearchResponse | Return the chunks most similar to the query, from the user's ready documents only. |

## Question Answering

| Method | Path | Auth | Request | Success | Description |
|---|---|---|---|---|---|
| `POST` | `/api/v1/ask` | 🔒 | AskRequest<br>`question`: string, `knowledge_base_ids`?: array | null, `top_k`?: integer | null | 200 AskResponse | Answer a question from the user's documents, with verified source citations. |

## Conversations

| Method | Path | Auth | Request | Success | Description |
|---|---|---|---|---|---|
| `GET` | `/api/v1/conversations` | 🔒 | — | 200 ConversationRead[] | List Conversations |
| `POST` | `/api/v1/conversations` | 🔒 | ConversationCreate<br>`title`?: string | null, `knowledge_base_id`?: string | null | 201 ConversationRead | Start a conversation, optionally scoped to one knowledge base. |
| `GET` | `/api/v1/conversations/{conv_id}` | 🔒 | — | 200 ConversationDetail | Get Conversation |
| `PATCH` | `/api/v1/conversations/{conv_id}` | 🔒 | ConversationUpdate<br>`title`: string | 200 ConversationRead | Rename Conversation |
| `DELETE` | `/api/v1/conversations/{conv_id}` | 🔒 | — | 204 — | Delete Conversation |
| `POST` | `/api/v1/conversations/{conv_id}/messages` | 🔒 | SendMessageRequest<br>`content`: string | 200 SendMessageResponse | Ask a question in a conversation. Recent turns are sent as history so follow-up |
| `POST` | `/api/v1/conversations/{conv_id}/messages/stream` | 🔒 | SendMessageRequest<br>`content`: string | 200 — | Like `POST /messages`, but streams the answer as server-sent events: |
| `PUT` | `/api/v1/messages/{message_id}/feedback` | 🔒 | FeedbackRequest<br>`value`: integer | null, `comment`?: string | null | 200 MessageRead | Rate an answer (helpful / not helpful, optional comment). Feeds Insights. |

## Dashboard

| Method | Path | Auth | Request | Success | Description |
|---|---|---|---|---|---|
| `GET` | `/api/v1/dashboard` | 🔒 | — | 200 DashboardStats | Dashboard |
| `GET` | `/api/v1/system/info` | 🔒 | — | 200 SystemInfo | Non-secret configuration (models, limits). Never includes keys. |

## Administration

| Method | Path | Auth | Request | Success | Description |
|---|---|---|---|---|---|
| `GET` | `/api/v1/roles` | 🔒 | — | 200 RoleInfo[] | The role hierarchy with each role's permissions. Any role; head-counts are |
| `GET` | `/api/v1/admin/users` | 🔒 | — | 200 AdminUserRead[] | All workspace users with activity counts. Admin only. |
| `PATCH` | `/api/v1/admin/users/{user_id}` | 🔒 | AdminUserUpdate<br>`role`?: Role | null, `is_active`?: boolean | null | 200 AdminUserRead | Change a user's role and/or activate/deactivate them. Admin only. |

## Insights & Audit

| Method | Path | Auth | Request | Success | Description |
|---|---|---|---|---|---|
| `GET` | `/api/v1/insights` | 🔒 | — | 200 Insights | Answer analytics and knowledge gaps (anonymised). Manager or Admin. |
| `GET` | `/api/v1/admin/audit` | 🔒 | — | 200 AuditPage | The audit trail, newest first, with cursor pagination. Admin only. |
