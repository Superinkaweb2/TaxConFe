import { useEffect, useState } from "react";
import {
  exportTrainingDataset,
  fetchPendingCurations,
  fetchSupervisorQueue,
  submitCurationFeedback
} from "../api/client";
import { useAppAuth } from "../auth/AuthBridge";
import type { CurationRecordDto } from "../types/api";

type QueueTab = "supervisor" | "pending";

export function CurationPage() {
  const { user } = useAppAuth();
  const isSupervisorOrAdmin = user?.role === "supervisor" || user?.role === "superadmin";
  const [activeQueue, setActiveQueue] = useState<QueueTab>(isSupervisorOrAdmin ? "supervisor" : "pending");
  const [pendingRecords, setPendingRecords] = useState<CurationRecordDto[]>([]);
  const [supervisorRecords, setSupervisorRecords] = useState<CurationRecordDto[]>([]);
  const [editedResponses, setEditedResponses] = useState<Record<string, string>>({});
  const [legalBases, setLegalBases] = useState<Record<string, string>>({});
  const [reviewerId, setReviewerId] = useState(user?.email || user?.name || "especialista");
  const [batchVersion, setBatchVersion] = useState("v0.3");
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

      if (action === "reject") {
        setMessage(`Consulta #${recordId.slice(0, 8)} descartada.`);
      } else if (updated.status === "approved") {
        setMessage(`Consulta #${recordId.slice(0, 8)} aprobada definitivamente para entrenamiento.`);
      } else {
        setMessage(`Consulta #${recordId.slice(0, 8)} enviada a la cola del Supervisor para aprobación final.`);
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

  const visibleRecords = activeQueue === "supervisor" && isSupervisorOrAdmin ? supervisorRecords : pendingRecords;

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

        <div className="actions-row">
          {isSupervisorOrAdmin && (
            <>
              <button
                type="button"
                className={activeQueue === "supervisor" ? "btn btn-primary" : "btn btn-secondary"}
                onClick={() => setActiveQueue("supervisor")}
              >
                Aprobación del Supervisor ({supervisorRecords.length})
              </button>
              <button
                type="button"
                className={activeQueue === "pending" ? "btn btn-primary" : "btn btn-secondary"}
                onClick={() => setActiveQueue("pending")}
              >
                Pendientes de Ingesta ({pendingRecords.length})
              </button>
            </>
          )}
          <button type="button" className="btn btn-secondary" onClick={() => void loadQueues()} disabled={loading}>
            Actualizar lista
          </button>
          {isSupervisorOrAdmin && (
            <button type="button" className="btn btn-navy" onClick={() => void handleExport()}>
              Exportar aprobados por Supervisor
            </button>
          )}
        </div>
      </div>

      {visibleRecords.length === 0 ? (
        <div className="card">
          <p className="chunk-body">
            {activeQueue === "supervisor" && isSupervisorOrAdmin
              ? "No hay consultas pre-aprobadas por Ingesta esperando visto bueno del Supervisor."
              : "No hay consultas pendientes de revisión en este momento."}
          </p>
        </div>
      ) : (
        visibleRecords.map((rec) => (
          <div key={rec.record_id} className="card">
            <div className="chunk-meta">
              <span className={`badge ${rec.status === "pending_supervisor" ? "badge-emerald" : "badge-amber"}`}>
                {rec.status === "pending_supervisor" ? "Pre-aprobada · Esperando Supervisor" : "Pendiente de revisión"}
              </span>
              <strong>Registro #{rec.record_id.slice(0, 8)}</strong>
              {rec.reviewer_user_id && <span className="badge">Revisado por: {rec.reviewer_user_id}</span>}
            </div>
            <p><strong>Consulta del contador:</strong> {rec.question}</p>

            <div className="field" style={{ marginBottom: 12 }}>
              <label htmlFor={`edit-${rec.record_id}`}>Respuesta del asistente (editable para corrección)</label>
              <textarea
                id={`edit-${rec.record_id}`}
                rows={4}
                value={editedResponses[rec.record_id] ?? rec.curated_response ?? rec.model_response}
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
                onClick={() => void handleAction(rec.record_id, "approve")}
              >
                {isSupervisorOrAdmin ? "Aprobar para entrenamiento" : "Enviar a Supervisor"}
              </button>
              <button
                type="button"
                className="btn btn-navy"
                onClick={() => void handleAction(rec.record_id, "edit")}
              >
                {isSupervisorOrAdmin ? "Corregir y aprobar" : "Corregir y enviar a Supervisor"}
              </button>
              <button
                type="button"
                className="btn btn-danger"
                onClick={() => void handleAction(rec.record_id, "reject")}
              >
                Descartar
              </button>
            </div>
          </div>
        ))
      )}
    </section>
  );
}
