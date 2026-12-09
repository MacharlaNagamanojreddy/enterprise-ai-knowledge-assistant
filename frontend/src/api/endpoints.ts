import { apiClient } from "./client";
import type {
  Conversation, ConversationDetail, DashboardStats, DocumentItem, DocumentStatus,
  KnowledgeBase, SendMessageResponse, SystemInfo, TokenResponse, User,
  AdminUser, RoleInfo, Role, Insights, AuditPage, SourceView, Message,
} from "./types";

const data = <T,>(p: Promise<{ data: T }>) => p.then((r) => r.data);

export const authApi = {
  login: (email: string, password: string) =>
    data<TokenResponse>(apiClient.post("/auth/login", { email, password })),
  register: (full_name: string, email: string, password: string) =>
    data<User>(apiClient.post("/auth/register", { full_name, email, password })),
  me: () => data<User>(apiClient.get("/auth/me")),
};

export const kbApi = {
  list: () => data<KnowledgeBase[]>(apiClient.get("/knowledge-bases")),
  get: (id: string) => data<KnowledgeBase>(apiClient.get(`/knowledge-bases/${id}`)),
  create: (name: string, description?: string) =>
    data<KnowledgeBase>(apiClient.post("/knowledge-bases", { name, description: description || null })),
  update: (id: string, body: { name?: string; description?: string | null }) =>
    data<KnowledgeBase>(apiClient.patch(`/knowledge-bases/${id}`, body)),
  remove: (id: string) => apiClient.delete(`/knowledge-bases/${id}`),
  documents: (id: string) => data<DocumentItem[]>(apiClient.get(`/knowledge-bases/${id}/documents`)),
  upload: (id: string, file: File, onProgress?: (pct: number) => void) => {
    const form = new FormData();
    form.append("file", file);
    return data<DocumentItem>(
      apiClient.post(`/knowledge-bases/${id}/documents`, form, {
        onUploadProgress: (e) => e.total && onProgress?.(Math.round((e.loaded / e.total) * 100)),
      }),
    );
  },
};

export const documentApi = {
  list: (params?: { knowledge_base_id?: string; status_filter?: DocumentStatus }) =>
    data<DocumentItem[]>(apiClient.get("/documents", { params })),
  remove: (id: string) => apiClient.delete(`/documents/${id}`),
  reprocess: (id: string) => data<DocumentItem>(apiClient.post(`/documents/${id}/reprocess`)),
  source: (id: string, chunkIndex: number, context = 1) =>
    data<SourceView>(apiClient.get(`/documents/${id}/chunks/${chunkIndex}`, { params: { context } })),
};

export const chatApi = {
  list: () => data<Conversation[]>(apiClient.get("/conversations")),
  get: (id: string) => data<ConversationDetail>(apiClient.get(`/conversations/${id}`)),
  create: (knowledge_base_id: string | null) =>
    data<Conversation>(apiClient.post("/conversations", { knowledge_base_id })),
  rename: (id: string, title: string) =>
    data<Conversation>(apiClient.patch(`/conversations/${id}`, { title })),
  remove: (id: string) => apiClient.delete(`/conversations/${id}`),
  send: (id: string, content: string) =>
    data<SendMessageResponse>(apiClient.post(`/conversations/${id}/messages`, { content })),
  feedback: (messageId: string, value: 1 | -1 | null, comment?: string) =>
    data<Message>(apiClient.put(`/messages/${messageId}/feedback`, { value, comment: comment || null })),
};

export const dashboardApi = {
  stats: () => data<DashboardStats>(apiClient.get("/dashboard")),
  system: () => data<SystemInfo>(apiClient.get("/system/info")),
};

export const adminApi = {
  users: () => data<AdminUser[]>(apiClient.get("/admin/users")),
  update: (id: string, body: { role?: Role; is_active?: boolean }) =>
    data<AdminUser>(apiClient.patch(`/admin/users/${id}`, body)),
  roles: () => data<RoleInfo[]>(apiClient.get("/roles")),
};

export const insightsApi = {
  get: (days = 30) => data<Insights>(apiClient.get("/insights", { params: { days } })),
  audit: (params: { action?: string; actor?: string; before?: string; limit?: number }) =>
    data<AuditPage>(apiClient.get("/admin/audit", { params })),
};
