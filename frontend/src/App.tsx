import { useState } from "react";
import { useAppAuth } from "./auth/AuthBridge";
import { BrandMarkIcon } from "./components/Icons";
import { Layout, type ActiveTab } from "./components/Layout";
import { ConsultationsPage } from "./pages/ConsultationsPage";
import { CurationPage } from "./pages/CurationPage";
import { DocumentsPage } from "./pages/DocumentsPage";
import { LandingPage } from "./pages/LandingPage";
import { UserManualPage } from "./pages/UserManualPage";

export function App() {
  const { isLoading, isAuthenticated, user } = useAppAuth();
  const [activeTab, setActiveTab] = useState<ActiveTab>("consultations");
  const canManageLibrary = user?.role === "superadmin" || user?.role === "ingesta";
  const canReviewCuration =
    user?.role === "superadmin" || user?.role === "supervisor" || user?.role === "ingesta";

  if (isLoading) {
    return (
      <div className="auth-loading-screen">
        <div className="auth-loading-card animate-fade-up">
          <BrandMarkIcon size={48} />
          <h2>Tax Con Fe</h2>
          <p>Preparando tu espacio tributario...</p>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <LandingPage />;
  }

  const resolvedTab: ActiveTab =
    (activeTab === "documents" && !canManageLibrary) ||
    (activeTab === "curation" && !canReviewCuration)
      ? "consultations"
      : activeTab;

  return (
    <Layout activeTab={resolvedTab} onSelectTab={setActiveTab}>
      {resolvedTab === "documents" && <DocumentsPage />}
      {resolvedTab === "consultations" && (
        <ConsultationsPage
          onOpenLibrary={canManageLibrary ? () => setActiveTab("documents") : undefined}
        />
      )}
      {resolvedTab === "curation" && <CurationPage />}
      {resolvedTab === "manual" && <UserManualPage />}
    </Layout>
  );
}

export default App;
