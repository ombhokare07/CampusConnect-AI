import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "@/components/Layout";
import { AnnouncementsProvider } from "@/contexts/AnnouncementsContext";
import { AuthProvider } from "@/contexts/AuthContext";
import { AdminPanelPage } from "@/pages/AdminPanelPage";
import { AnnouncementDetailPage } from "@/pages/AnnouncementDetailPage";
import { AuthPage } from "@/pages/AuthPage";
import { CategoryPage } from "@/pages/CategoryPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { NotificationsPage } from "@/pages/NotificationsPage";
import { ProfilePage } from "@/pages/ProfilePage";
import { ProtectedRoute } from "@/components/ProtectedRoute";

export function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AnnouncementsProvider>
          <Routes>
            <Route path="/login" element={<AuthPage initialMode="login" />} />
            <Route path="/register" element={<AuthPage initialMode="register" />} />
            <Route
              path="/*"
              element={
                <Layout>
                  <Routes>
                    <Route path="/" element={<DashboardPage />} />
                    <Route path="/category/:slug" element={<CategoryPage mode="category" />} />
                    <Route path="/important" element={<CategoryPage mode="important" />} />
                    <Route element={<ProtectedRoute staffOnly />}>
                      <Route path="/archives" element={<CategoryPage mode="archives" />} />
                    </Route>
                    <Route path="/announcements/:id" element={<AnnouncementDetailPage />} />
                    <Route element={<ProtectedRoute />}>
                      <Route path="/saved" element={<CategoryPage mode="saved" />} />
                      <Route path="/notifications" element={<NotificationsPage />} />
                      <Route path="/profile" element={<ProfilePage />} />
                    </Route>
                    <Route element={<ProtectedRoute staffOnly />}>
                      <Route path="/admin" element={<AdminPanelPage />} />
                    </Route>
                    <Route path="*" element={<Navigate to="/" replace />} />
                  </Routes>
                </Layout>
              }
            />
          </Routes>
        </AnnouncementsProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
