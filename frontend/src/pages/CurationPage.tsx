import { useEffect, useMemo, useState } from "react";
import {
  exportTrainingDataset,
  fetchPendingCurations,
  fetchSupervisorQueue,
  submitCurationFeedback
} from "../api/client";
import { useAppAuth } from "../auth/AuthBridge";
import type { CurationRecordDto } from "../types/api";

type QueueTab = "supervisor" | "pending";
type EvidenceFilter = "all" | "answered" | "insufficient";

const PAGE_SIZE = 10;

function isInsufficientRecord(rec: CurationRecordDto): boolean {
  const txt = (rec.curated_response ?? rec.model_response ?? "").toLowerCase();
  return txt.includes("insuficiencia de evidencia normativa") || txt.includes("evidencia insuficiente");
}

export function CurationPage() {
  const { user } = useAppAuth();
  const isSupervisorOrAdmin = user?.role === "supervisor" || user?.role === "superadmin";
  const [activeQueue, setActiveQueue] = useState<QueueTab>(isSupervisorOrAdmin ? "supervisor" : "pending");
  const [pendingRecords, setPendingRecords] = useState<CurationRecordDto[]>([]);
  const [supervisorRecords, setSupervisorRecords] = useState<CurationRecordDto[]>([]);
  const [editedResponses, setEditedResponses] = useState<Record<string, string>>({});
  const [legalBases, setLegalBases] = useState<Record<string, string>>({});
  const [editingIds, setEditingIds] = useState<Record<string, boolean>>({});
  const [confirmRejectId, setConfirmRejectId] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [evidenceFilter, setEvidenceFilter] = useState<EvidenceFilter>("all");
  const [page, setPage] = useState(1);
  const [reviewerId, setReviewerId] = useState(user?.email || user?.name || "especialista");
  const [batchVersion, setBatchVersion] = useState("v0.4");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function loadQueues() {
    setLoading(true);
    setError(null);
    try {
      const [pendingItems, supervisorItems] = await Promise.all([
        fetchPendingCurations(),
        isSupervisorOrAdmin ? fetchSupervisorQueue() : Promise.resolve([])
      ]);
      setPendingRecords(pendingItems);
      setSupervisorRecords(supervisorItems);

      const initialEdits: Record<string, string> = {};
      const initialBases: Record<string, string> = {};
      for (const item of [...supervisorItems, ...pendingItems]) {
        initialEdits[item.record_id] = item.curated_response ?? item.model_response;
        initialBases[item.record_id] = (item.verified_legal_basis ?? []).join(", ");
      }
      setEditedResponses(initialEdits);
      setLegalBases(initialBases);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudieron cargar las consultas pendientes.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadQueues();
  }, [isSupervisorOrAdmin]);

  useEffect(() => {
    setPage(1);
    setConfirmRejectId(null);
  }, [activeQueue, searchQuery, evidenceFilter]);

  async function handleAction(recordId: string, action: "approve" | "edit" | "reject") {
    setError(null);
    setMessage(null);
    try {
      const basisRaw = legalBases[recordId] ?? "";
      const verifiedLegalBasis = basisRaw
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean);

      const updated = await submitCurationFeedback({
        consultation_id: recordId,
        action,
        curated_response: action === "edit" ? editedResponses[recordId] : undefined,
        verified_legal_basis: verifiedLegalBasis,
        reviewer_user_id: reviewerId,
        reviewer_role: user?.role ?? "ingesta"
      });

      setEditingIds((prev) => ({ ...prev, [recordId]: false }));
      setConfirmRejectId(null);

      if (action === "reject") {
        setMessage("Consulta descartada correctamente.");
      } else if (updated.status === "approved") {
        setMessage("Consulta aprobada definitivamente para entrenamiento.");
      } else {
        setMessage("Consulta enviada a la cola del Supervisor para aprobación final.");
      }
      await loadQueues();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo guardar la revisión.");
    }
  }

  async function handleExport() {
    setError(null);
    setMessage(null);
    try {
      await exportTrainingDataset(batchVersion);
      setMessage(
        `Paquete de entrenamiento ${batchVersion} generado únicamente con casos aprobados por Supervisor.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo exportar el paquete de aprendizaje.");
    }
  }

  const baseRecords = activeQueue === "supervisor" && isSupervisorOrAdmin ? supervisorRecords : pendingRecords;

  const filteredRecords = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return baseRecords.filter((rec) => {
      const insuf = isInsufficientRecord(rec);
      if (evidenceFilter === "insufficient" && !insuf) {
        return false;
      }
      if (evidenceFilter === "answered" && insuf) {
        return false;
      }
      if (q) {
        const hay = `${rec.question} ${rec.curated_response ?? rec.model_response}`.toLowerCase();
        if (!hay.includes(q)) {
          return false;
        }
      }
      return true;
    });
  }, [baseRecords, searchQuery, evidenceFilter]);

  const totalPages = Math.max(1, Math.ceil(filteredRecords.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const paginatedRecords = filteredRecords.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  return (
    <section className="page-scroll">
      <div className="page-header">
        <h2>Revisión y Aprendizaje Continuo</h2>
        <p>
          {isSupervisorOrAdmin
            ? "Revisa y otorga la aprobación definitiva para que las respuestas validadas pasen al entrenamiento del asistente."
            : "Pre-aprueba o corrige respuestas del asistente. Cada revisión pasará al Supervisor antes de entrar a entrenamiento."}
        </p>
      </div>

      <div className="card">
        <h3>Control de Revisor</h3>
        {error && <div className="alert alert-error">{error}</div>}
        {message && <div className="alert alert-success">{message}</div>}

        <div className="form-grid">
          <div className="field">
            <label htmlFor="reviewer-id">Especialista Revisor</label>
            <input
              id="reviewer-id"
              type="text"
              value={reviewerId}
              onChange={(e) => setReviewerId(e.target.value)}
            />
          </div>
          {isSupervisorOrAdmin && (
            <div className="field">
              <label htmlFor="batch-version">Versión de entrenamiento</label>
              <input
                id="batch-version"
                type="text"
                value={batchVersion}
                onChange={(e) => setBatchVersion(e.target.value)}
              />
            </div>
          )}
        </div>

        <div className="curation-toolbar">
          {isSupervisorOrAdmin && (
            <div className="segmented-tabs" role="tablist">
              <button
                type="button"
                role="tab"
                aria-selected={activeQueue === "supervisor"}
                className={`segmented-tab ${activeQueue === "supervisor" ? "active" : ""}`}
                onClick={() => setActiveQueue("supervisor")}
              >
                Aprobación del Supervisor
                <span className="tab-count">{supervisorRecords.length}</span>
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeQueue === "pending"}
                className={`segmented-tab ${activeQueue === "pending" ? "active" : ""}`}
                onClick={() => setActiveQueue("pending")}
              >
                Pendientes de Ingesta
                <span className="tab-count">{pendingRecords.length}</span>
              </button>
            </div>
          )}

          <div className="curation-toolbar-actions">
            <button type="button" className="btn btn-secondary" onClick={() => void loadQueues()} disabled={loading}>
              {loading ? "Actualizando..." : "Actualizar lista"}
            </button>
            {isSupervisorOrAdmin && (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => void handleExport()}
                disabled={loading}
              >
                Exportar aprobados ({batchVersion})
              </button>
            )}
          </div>
        </div>

        <div className="filter-toolbar" style={{ marginTop: 14, marginBottom: 0 }}>
          <input
            type="search"
            className="filter-search-input"
            placeholder="Buscar consulta o respuesta en esta cola..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
          <select
            className="filter-select"
            value={evidenceFilter}
            onChange={(e) => setEvidenceFilter(e.target.value as EvidenceFilter)}
            aria-label="Filtrar por tipo de respuesta"
          >
            <option value="all">Todas las respuestas ({baseRecords.length})</option>
            <option value="answered">Solo con respuesta normativa</option>
            <option value="insufficient">Solo evidencia insuficiente</option>
          </select>
        </div>
      </div>

      {filteredRecords.length === 0 ? (
        <div className="card">
          <p className="chunk-body">
            {baseRecords.length === 0
              ? activeQueue === "supervisor" && isSupervisorOrAdmin
                ? "No hay consultas pre-aprobadas por Ingesta esperando visto bueno del Supervisor."
                : "No hay consultas pendientes de revisión en este momento."
              : "No hay consultas que coincidan con la búsqueda o filtro seleccionado."}
          </p>
        </div>
      ) : (
        <>
          {paginatedRecords.map((rec) => {
            const isEditing = Boolean(editingIds[rec.record_id]);
            const insuf = isInsufficientRecord(rec);
            const originalText = rec.curated_response ?? rec.model_response;
            const currentDraft = editedResponses[rec.record_id] ?? originalText;
            const hasChanges =
              currentDraft.trim() !== originalText.trim() ||
              (legalBases[rec.record_id] ?? "").trim() !== (rec.verified_legal_basis ?? []).join(", ").trim();

            return (
              <div key={rec.record_id} className="card curation-card">
                <div className="chunk-meta">
                  <span className={`badge nowrap-badge ${rec.status === "pending_supervisor" ? "badge-emerald" : "badge-amber"}`}>
                    {rec.status === "pending_supervisor" ? "Pre-aprobada · Esperando Supervisor" : "Pendiente de revisión"}
                  </span>
                  {insuf && <span className="badge badge-amber nowrap-badge">Evidencia insuficiente</span>}
                  {rec.reviewer_user_id && <span className="badge nowrap-badge">Revisado por: {rec.reviewer_user_id}</span>}
                </div>

                <p className="curation-question">{rec.question}</p>

                {!isEditing ? (
                  <>
                    <div className="curation-preview-box">{originalText}</div>
                    {(rec.verified_legal_basis ?? []).length > 0 && (
                      <p className="curation-basis-line">
                        <strong>Base legal:</strong> {(rec.verified_legal_basis ?? []).join(" · ")}
                      </p>
                    )}
                    <div className="actions-row" style={{ marginTop: 12 }}>
                      {!insuf && (
                        <button
                          type="button"
                          className="btn btn-primary"
                          onClick={() => void handleAction(rec.record_id, "approve")}
                        >
                          {isSupervisorOrAdmin ? "Aprobar para entrenamiento" : "Enviar a Supervisor"}
                        </button>
                      )}
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() => {
                          setEditingIds((prev) => ({ ...prev, [rec.record_id]: true }));
                          if (insuf && currentDraft === originalText) {
                            setEditedResponses((prev) => ({ ...prev, [rec.record_id]: "" }));
                          }
                        }}
                      >
                        {insuf ? "Redactar criterio correcto" : "Corregir"}
                      </button>
                      {confirmRejectId === rec.record_id ? (
                        <>
                          <button
                            type="button"
                            className="btn btn-danger"
                            onClick={() => void handleAction(rec.record_id, "reject")}
                          >
                            Confirmar descarte
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() => setConfirmRejectId(null)}
                          >
                            Cancelar
                          </button>
                        </>
                      ) : (
                        <button
                          type="button"
                          className="btn btn-danger-outline"
                          onClick={() => setConfirmRejectId(rec.record_id)}
                        >
                          Descartar
                        </button>
                      )}
                    </div>
                  </>
                ) : (
                  <>
                    <div className="field" style={{ marginBottom: 12 }}>
                      <label htmlFor={`edit-${rec.record_id}`}>Respuesta verificada</label>
                      <textarea
                        id={`edit-${rec.record_id}`}
                        rows={4}
                        placeholder="Escribe la orientación tributaria precisa y verificada..."
                        value={currentDraft}
                        onChange={(e) =>
                          setEditedResponses((prev) => ({ ...prev, [rec.record_id]: e.target.value }))
                        }
                      />
                    </div>

                    <div className="field" style={{ marginBottom: 12 }}>
                      <label htmlFor={`basis-${rec.record_id}`}>Base legal verificada (separada por comas)</label>
                      <input
                        id={`basis-${rec.record_id}`}
                        type="text"
                        placeholder="Ej. D.S. 055-99-EF Art. 17, Ley 29666"
                        value={legalBases[rec.record_id] ?? ""}
                        onChange={(e) =>
                          setLegalBases((prev) => ({ ...prev, [rec.record_id]: e.target.value }))
                        }
                      />
                    </div>

                    <div className="actions-row">
                      <button
                        type="button"
                        className="btn btn-primary"
                        disabled={!currentDraft.trim() || !hasChanges}
                        onClick={() => void handleAction(rec.record_id, "edit")}
                      >
                        {isSupervisorOrAdmin ? "Guardar corrección y aprobar" : "Guardar y enviar a Supervisor"}
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() => setEditingIds((prev) => ({ ...prev, [rec.record_id]: false }))}
                      >
                        Cancelar edición
                      </button>
                    </div>
                  </>
                )}
              </div>
            );
          })}

          {totalPages > 1 && (
            <div className="card" style={{ padding: "12px 18px" }}>
              <div className="pagination-bar" style={{ marginTop: 0 }}>
                <span className="pagination-info">
                  Mostrando {(safePage - 1) * PAGE_SIZE + 1}–{Math.min(safePage * PAGE_SIZE, filteredRecords.length)} de {filteredRecords.length}
                </span>
                <div style={{ display: "flex", gap: 8 }}>
                  <button
                    type="button"
                    className="btn btn-secondary btn-xs"
                    disabled={safePage <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                  >
                    Anterior
                  </button>
                  <span className="pagination-page">
                    Página {safePage} de {totalPages}
                  </span>
                  <button
                    type="button"
                    className="btn btn-secondary btn-xs"
                    disabled={safePage >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  >
                    Siguiente
                  </button>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}
