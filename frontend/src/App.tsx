import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AuthProvider } from "@/auth/AuthContext";
import { ThemeProvider } from "@/lib/theme";
import { InsightsPage } from "@/pages/InsightsPage";
import { AuditLogPage } from "@/pages/AuditLogPage";
import { GuestRoute, ProtectedRoute, RequirePermission } from "@/auth/ProtectedRoute";
import { ToastProvider } from "@/components/ui/Toast";
import { AppLayout } from "@/components/layout/AppLayout";
import { LoginPage } from "@/pages/LoginPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { KnowledgeBasesPage } from "@/pages/KnowledgeBasesPage";
import { KnowledgeBaseDetailPage } from "@/pages/KnowledgeBaseDetailPage";
import { DocumentsPage } from "@/pages/DocumentsPage";
import { ChatPage } from "@/pages/ChatPage";
import { ChatHistoryPage } from "@/pages/ChatHistoryPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { AdminUsersPage } from "@/pages/AdminUsersPage";

export default function App() {
  return (
    <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <Routes>
            <Route element={<GuestRoute />}>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
            </Route>
            <Route element={<ProtectedRoute />}>
              <Route element={<AppLayout />}>
                <Route index element={<DashboardPage />} />
                <Route path="knowledge-bases" element={<KnowledgeBasesPage />} />
                <Route path="knowledge-bases/:kbId" element={<KnowledgeBaseDetailPage />} />
                <Route path="documents" element={<DocumentsPage />} />
                <Route path="chat" element={<ChatPage />} />
                <Route path="chat/:conversationId" element={<ChatPage />} />
                <Route path="history" element={<ChatHistoryPage />} />
                <Route path="settings" element={<SettingsPage />} />
                <Route element={<RequirePermission permission="manage_users" />}>
                  <Route path="admin/users" element={<AdminUsersPage />} />
                  <Route path="admin/audit" element={<AuditLogPage />} />
                </Route>
                <Route element={<RequirePermission permission="view_insights" />}>
                  <Route path="insights" element={<InsightsPage />} />
                </Route>
                <Route path="*" element={<NotFoundPage />} />
              </Route>
            </Route>
          </Routes>
        </AuthProvider>
      </ToastProvider>
      </ThemeProvider>
    </BrowserRouter>
  );
}
