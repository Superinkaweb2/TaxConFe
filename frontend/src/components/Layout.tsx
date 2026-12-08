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

          <p className="nav-section-label">Módulos IA</p>
          <nav className="sidebar-nav">
            <button
              type="button"
              className={`nav-item ${activeTab === "consultations" ? "active" : ""}`}
              onClick={() => onSelectTab("consultations")}
            >
              <span>Consola de Consultas</span>
              <span className="nav-desc">Chat tributario + citas FV 621/617</span>
            </button>
            <button
              type="button"
              className={`nav-item ${activeTab === "documents" ? "active" : ""}`}
              onClick={() => onSelectTab("documents")}
            >
              <span>Documentos Normativos</span>
              <span className="nav-desc">Carga PDF/TXT y jerarquía 1–5</span>
            </button>
            <button
              type="button"
              className={`nav-item ${activeTab === "curation" ? "active" : ""}`}
              onClick={() => onSelectTab("curation")}
            >
              <span>Curaduría HITL</span>
              <span className="nav-desc">Validar, corregir y exportar .jsonl</span>
            </button>
          </nav>

          <p className="nav-section-label" style={{ marginTop: 18 }}>Ayuda y Capacitación</p>
          <nav className="sidebar-nav">
            <button
              type="button"
              className={`nav-item ${activeTab === "manual" ? "active" : ""}`}
              onClick={() => onSelectTab("manual")}
            >
              <span>Manual de Usuario</span>
              <span className="nav-desc">Guía paso a paso y glosario</span>
            </button>
          </nav>
        </div>

        <div className="sidebar-footer">
          <div className="status-pill">
            <span className="status-dot" />
            <span>PyTorch 4-bit · GPU bajo demanda</span>
          </div>
          <div className="status-pill">
            <span className="status-dot" />
            <span>Supabase · Base Normativa</span>
          </div>
        </div>
      </aside>

      <main className="main-viewport">{children}</main>
    </div>
  );
}
