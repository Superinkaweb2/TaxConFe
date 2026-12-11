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
  const { isLoading, isAuthenticated } = useAppAuth();
  const [activeTab, setActiveTab] = useState<ActiveTab>("consultations");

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

  return (
    <Layout activeTab={activeTab} onSelectTab={setActiveTab}>
      {activeTab === "documents" && <DocumentsPage />}
      {activeTab === "consultations" && <ConsultationsPage />}
      {activeTab === "curation" && <CurationPage />}
      {activeTab === "manual" && <UserManualPage />}
    </Layout>
  );
}

export default App;
