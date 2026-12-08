import { useState } from "react";
import { Layout, type ActiveTab } from "./components/Layout";
import { ConsultationsPage } from "./pages/ConsultationsPage";
import { CurationPage } from "./pages/CurationPage";
import { DocumentsPage } from "./pages/DocumentsPage";
import { UserManualPage } from "./pages/UserManualPage";

export function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("consultations");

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
