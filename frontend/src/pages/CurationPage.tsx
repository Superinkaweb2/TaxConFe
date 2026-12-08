import { useEffect, useState } from "react";
import {
  exportTrainingDataset,
  fetchPendingCurations,
  submitCurationFeedback
} from "../api/client";
import type { CurationRecordDto } from "../types/api";

export function CurationPage() {
  const [records, setRecords] = useState<CurationRecordDto[]>([]);
  const [editedResponses, setEditedResponses] = useState<Record<string, string>>({});
  const [legalBases, setLegalBases] = useState<Record<string, string>>({});
  const [reviewerId, setReviewerId] = useState("contador_revisor_1");
  const [batchVersion, setBatchVersion] = useState("v0.2");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function loadPending() {
    setLoading(true);
    setError(null);
    try {
      const items = await fetchPendingCurations();
      setRecords(items);
      const initialEdits: Record<string, string> = {};
      for (const item of items) {
        initialEdits[item.record_id] = item.curated_response ?? item.model_response;
      }
      setEditedResponses(initialEdits);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudieron cargar las curadurías pendientes");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadPending();
  }, []);

  async function handleAction(recordId: string, action: "approve" | "edit" | "reject") {
    setError(null);
    setMessage(null);
    try {
      const basisRaw = legalBases[recordId] ?? "";
      const verifiedLegalBasis = basisRaw
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean);

      await submitCurationFeedback({
        consultation_id: recordId,
        action,
        curated_response: action === "edit" ? editedResponses[recordId] : undefined,
        verified_legal_basis: verifiedLegalBasis,
        reviewer_user_id: reviewerId
      });
      setMessage(`Registro ${recordId.slice(0, 8)} actualizado (${action}).`);
      await loadPending();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error al guardar curaduría");
    }
  }

  async function handleExport() {
    setError(null);
    setMessage(null);
    try {
      const result = await exportTrainingDataset(batchVersion);
      setMessage(`Dataset exportado listo para QLoRA: ${result.dataset_path}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error al exportar dataset");
    }
  }

  return (
    <section className="page-scroll">
      <div className="page-header">
        <h2>Panel de Curaduría y Entrenamiento Continuo (HITL)</h2>
        <p>Valida, corrige y asigna base legal exacta a cada respuesta para generar los lotes .jsonl de entrenamiento QLoRA.</p>
      </div>

      <div className="card">
        <h3>Control de Revisor y Exportación</h3>
        {error && <div className="alert alert-error">{error}</div>}
        {message && <div className="alert alert-success">{message}</div>}

        <div className="form-grid">
          <div className="field">
            <label htmlFor="reviewer-id">Revisor (Contador)</label>
            <input
              id="reviewer-id"
              type="text"
              value={reviewerId}
              onChange={(e) => setReviewerId(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="batch-version">Versión de lote .jsonl a exportar</label>
            <input
              id="batch-version"
              type="text"
              value={batchVersion}
              onChange={(e) => setBatchVersion(e.target.value)}
            />
          </div>
        </div>

        <div className="actions-row">
          <button type="button" className="btn btn-secondary" onClick={() => void loadPending()} disabled={loading}>
            Actualizar pendientes
          </button>
          <button type="button" className="btn btn-navy" onClick={() => void handleExport()}>
            Exportar aprobados a .jsonl
          </button>
        </div>
      </div>

      {records.length === 0 ? (
        <div className="card">
          <p className="chunk-body">No hay consultas pendientes de curaduría en este momento.</p>
        </div>
      ) : (
        records.map((rec) => (
          <div key={rec.record_id} className="card">
            <div className="chunk-meta">
              <span className="badge badge-amber">Pendiente de revisión</span>
              <strong>ID #{rec.record_id.slice(0, 8)}</strong>
            </div>
            <p><strong>Consulta del contador:</strong> {rec.question}</p>

            <div className="field" style={{ marginBottom: 12 }}>
              <label htmlFor={`edit-${rec.record_id}`}>Respuesta del modelo (editable para corrección)</label>
              <textarea
                id={`edit-${rec.record_id}`}
                rows={4}
                value={editedResponses[rec.record_id] ?? rec.model_response}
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
                Aprobar respuesta
              </button>
              <button
                type="button"
                className="btn btn-navy"
                onClick={() => void handleAction(rec.record_id, "edit")}
              >
                Guardar corrección
              </button>
              <button
                type="button"
                className="btn btn-danger"
                onClick={() => void handleAction(rec.record_id, "reject")}
              >
                Rechazar
              </button>
            </div>
          </div>
        ))
      )}
    </section>
  );
}
