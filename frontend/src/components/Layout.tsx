import type { ReactNode } from "react";

export type ActiveTab = "documents" | "consultations" | "curation" | "manual";

interface LayoutProps {
  activeTab: ActiveTab;
  onSelectTab: (tab: ActiveTab) => void;
  children: ReactNode;
}

export function Layout({ activeTab, onSelectTab, children }: LayoutProps) {
  return (
    <div className="workspace-shell">
      <aside className="sidebar">
        <div>
          <div className="sidebar-brand">
            <div className="brand-mark">
              <div className="brand-emblem">TF</div>
              <div>
                <h1 className="brand-title">tax_con_fe</h1>
                <p className="brand-sub">Estudio Tributario Perú</p>
              </div>
            </div>
          </div>

          <p className="nav-section-label">Espacio de Trabajo</p>
          <nav className="sidebar-nav">
            <button
              type="button"
              className={`nav-item ${activeTab === "consultations" ? "active" : ""}`}
              onClick={() => onSelectTab("consultations")}
            >
              <span>Consultas Tributarias</span>
              <span className="nav-desc">Asistente legal FV 621 y FV 617</span>
            </button>
            <button
              type="button"
              className={`nav-item ${activeTab === "documents" ? "active" : ""}`}
              onClick={() => onSelectTab("documents")}
            >
              <span>Biblioteca Normativa</span>
              <span className="nav-desc">Leyes, informes SUNAT y RTF</span>
            </button>
            <button
              type="button"
              className={`nav-item ${activeTab === "curation" ? "active" : ""}`}
              onClick={() => onSelectTab("curation")}
            >
              <span>Revisión y Aprendizaje</span>
              <span className="nav-desc">Validar y corregir respuestas</span>
            </button>
          </nav>

          <p className="nav-section-label" style={{ marginTop: 18 }}>Ayuda</p>
          <nav className="sidebar-nav">
            <button
              type="button"
              className={`nav-item ${activeTab === "manual" ? "active" : ""}`}
              onClick={() => onSelectTab("manual")}
            >
              <span>Manual de Usuario</span>
              <span className="nav-desc">Guía paso a paso y conceptos</span>
            </button>
          </nav>
        </div>

        <div className="sidebar-footer">
          <div className="status-pill">
            <span className="status-dot" />
            <span>Asistente Tributario · Activo</span>
          </div>
          <div className="status-pill">
            <span className="status-dot" />
            <span>Base Normativa Perú · Conectada</span>
          </div>
        </div>
      </aside>

      <main className="main-viewport">{children}</main>
    </div>
  );
}
