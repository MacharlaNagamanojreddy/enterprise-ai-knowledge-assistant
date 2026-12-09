// Mirrors backend Pydantic schemas (app/schemas/*). Keep in sync with the API.

export type DocumentStatus = "pending" | "processing" | "ready" | "failed";
export type Role = "viewer" | "member" | "manager" | "admin";
export type Permission =
  | "view_content" | "chat" | "upload_documents"
  | "manage_all_documents" | "manage_knowledge_bases" | "view_insights" | "manage_users";

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  role: Role;
  permissions: Permission[];
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: User;
}

export interface KnowledgeBase {
  id: string;
  name: string;
  description: string | null;
  document_count: number;
  created_by: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentItem {
  id: string;
  knowledge_base_id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  status: DocumentStatus;
  error_message: string | null;
  chunk_count: number;
  uploaded_by: string | null;
  uploaded_by_id: string;
  created_at: string;
  updated_at: string;
}

export interface Citation {
  number: number;
  document_id: string;
  document_name: string;
  chunk_id: string;
  chunk_index: number;
  page_start: number | null;
  page_end: number | null;
  excerpt: string;
  score: number;
}

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  found?: boolean | null;
  grounded?: boolean | null;
  feedback?: 1 | -1 | null;
  latency_ms?: number | null;
  created_at: string;
}

export interface Conversation {
  id: string;
  title: string;
  knowledge_base_id: string | null;
  knowledge_base_name: string | null;
  message_count: number;
  last_message_preview: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends Conversation {
  messages: Message[];
}

export interface SendMessageResponse {
  conversation: Conversation;
  user_message: Message;
  assistant_message: Message;
  grounded: boolean;
  found: boolean;
}

export interface DashboardStats {
  total_documents: number;
  total_knowledge_bases: number;
  total_conversations: number;
  total_chunks: number;
  total_users: number | null;
  documents_by_status: Record<DocumentStatus, number>;
  documents_by_type: Record<"PDF" | "DOCX" | "TXT", number>;
  uploads_last_14_days: { date: string; count: number }[];
  recent_documents: DocumentItem[];
  recent_conversations: Conversation[];
}

export interface SystemInfo {
  ai_configured: boolean;
  llm_provider: string;
  llm_model: string;
  embedding_model: string;
  embedding_dimensions: number;
  api_base_host: string;
  max_upload_size_mb: number;
  allowed_file_types: string[];
  chunk_size_tokens: number;
  chunk_overlap_tokens: number;
  retrieval_top_k: number;
  retrieval_min_score: number;
}

export interface AdminUser {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
  documents_uploaded: number;
  conversations: number;
}

export interface RoleInfo {
  role: Role;
  level: number;
  description: string;
  permissions: Permission[];
  user_count: number | null;
}

export interface Insights {
  days: number;
  questions: number;
  answered: number;
  unanswered: number;
  answer_rate: number | null;
  grounded_rate: number | null;
  helpful: number;
  not_helpful: number;
  satisfaction: number | null;
  avg_latency_ms: number | null;
  p95_latency_ms: number | null;
  active_askers: number;
  per_day: { date: string; questions: number; unanswered: number }[];
  knowledge_gaps: { question: string; times_asked: number; last_asked: string }[];
  negative_feedback: { question: string; answer: string; comment: string | null; at: string }[];
  top_documents: { document_id: string; document_name: string; citations: number }[];
}

export interface AuditEvent {
  id: string;
  actor_email: string | null;
  action: string;
  target_type: string | null;
  target_id: string | null;
  summary: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface AuditPage {
  events: AuditEvent[];
  actions: string[];
  next_before: string | null;
}

export interface SourceView {
  document: DocumentItem;
  focus_index: number;
  chunks: { chunk_index: number; content: string; page_start: number | null; page_end: number | null }[];
  total_chunks: number;
}
