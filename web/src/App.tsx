import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { useThemeSync } from "@/hooks/useThemeSync";
import HomePage from "@/pages/HomePage";
import ChatPage from "@/pages/ChatPage";
import WorkspacePage from "@/pages/WorkspacePage";
import IntelligencePage from "@/pages/IntelligencePage";
import IndiaPage from "@/pages/IndiaPage";
import OrganizationsPage from "@/pages/OrganizationsPage";
import LibraryPage from "@/pages/LibraryPage";
import NotebookPage from "@/pages/NotebookPage";
import HistoryPage from "@/pages/HistoryPage";
import SettingsPage from "@/pages/SettingsPage";

export default function App() {
  useThemeSync();
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/chat" element={<ChatPage />} />
        <Route path="/chat/:threadId" element={<ChatPage />} />
        <Route path="/workspace" element={<WorkspacePage />} />
        <Route path="/intelligence" element={<IntelligencePage />} />
        <Route path="/india" element={<IndiaPage />} />
        <Route path="/organizations" element={<OrganizationsPage />} />
        <Route path="/library" element={<LibraryPage />} />
        <Route path="/notebook" element={<NotebookPage />} />
        <Route path="/history" element={<HistoryPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}