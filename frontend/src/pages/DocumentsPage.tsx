import { type DragEvent, useEffect, useRef, useState } from "react";
import {
  fetchNormativeDocuments,
  importNormativeUrl,
  syncOfficialSources,
  uploadNormativeDocument
} from "../api/client";
import { UploadCloudIcon } from "../components/Icons";
import type { DocumentListItemDto, OfficialSyncReportDto } from "../types/api";

const HIERARCHY_LABELS: Record<number, string> = {
  1: "Nivel 1 · Norma vigente",
  2: "Nivel 2 · Informe / Oficio SUNAT",
  3: "Nivel 3 · RTF Observancia Obligatoria",
  4: "Nivel 4 · Otras RTF / Casaciones",
  5: "Nivel 5 · Señal especialista (no citable)"
};

const OFFICIAL_SOURCES = [
  { key: "sunat", name: "SUNAT", url: "sunat.gob.pe", desc: "TUO IGV/Renta, informes y resoluciones" },
  { key: "el_peruano", name: "El Peruano", url: "elperuano.pe", desc: "Normas Legales tributarias y MEF" },
  { key: "congreso", name: "Congreso", url: "congreso.gob.pe", desc: "Archivo Digital de la Legislación" },
  { key: "gob_pe_congreso", name: "Gob.pe Congreso", url: "gob.pe/congreso", desc: "Publicaciones legislativas vigentes" },
  { key: "tribunal_fiscal_gob", name: "Tribunal Fiscal (Gob.pe)", url: "gob.pe/72915", desc: "Portal oficial del Tribunal Fiscal" },
  { key: "tribunal_fiscal_mef", name: "Tribunal Fiscal (MEF)", url: "mef.gob.pe", desc: "Jurisprudencia y resoluciones RTF" },
  { key: "sbs", name: "SBS", url: "sbs.gob.pe", desc: "Tipos de cambio y normativa financiera" }
];

export function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentListItemDto[]>([]);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [overrideNorm, setOverrideNorm] = useState("");
  const [overrideLevel, setOverrideLevel] = useState("");
  const [importUrl, setImportUrl] = useState("");
  const [importingUrl, setImportingUrl] = useState(false);
  const [syncReport, setSyncReport] = useState<OfficialSyncReportDto | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  async function loadDocuments() {
    setLoadingDocs(true);
    try {
      const items = await fetchNormativeDocuments();
      setDocuments(items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudieron cargar las normas registradas.");
    } finally {
      setLoadingDocs(false);
    }
  }

  useEffect(() => {
    void loadDocuments();
  }, []);

  async function processFiles(fileList: FileList | null) {
    if (!fileList || fileList.length === 0) {
      return;
    }
    setUploading(true);
    setError(null);
    setSuccess(null);

    const summaries: string[] = [];
    try {
      for (const file of Array.from(fileList)) {
        const formData = new FormData();
        formData.append("file", file);
        if (showAdvanced && overrideNorm.trim()) {
          formData.append("norm_number", overrideNorm.trim());
        }
        if (showAdvanced && overrideLevel) {
          formData.append("hierarchy_level", overrideLevel);
        }
        const res = await uploadNormativeDocument(formData);
        summaries.push(
          `${res.norm_number} (Nivel ${res.hierarchy_level} · ${res.chunks_indexed} secciones)`
        );
      }
      setSuccess(`Norma registrada automáticamente: ${summaries.join(" | ")}`);
      setOverrideNorm("");
      setOverrideLevel("");
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
      await loadDocuments();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo procesar el archivo.");
    } finally {
      setUploading(false);
    }
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    void processFiles(event.dataTransfer.files);
  }

  async function handleImportUrl() {
    const trimmed = importUrl.trim();
    if (!trimmed) {
      return;
    }
    setImportingUrl(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await importNormativeUrl(trimmed);
      setSuccess(
        `Enlace importado: ${res.norm_number} (Nivel ${res.hierarchy_level} · ${res.chunks_indexed} secciones)`
      );
      setImportUrl("");
      await loadDocuments();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo importar la URL indicada.");
    } finally {
      setImportingUrl(false);
    }
  }

  async function handleSyncOfficial() {
    setSyncing(true);
    setError(null);
    setSuccess(null);
    setSyncReport(null);
    try {
      const report = await syncOfficialSources(undefined, 3);
      setSyncReport(report);
      const totalAlready = report.sources.reduce((acc, s) => acc + s.skipped_duplicates, 0);
      setSuccess(
        `Sincronización completada: ${report.total_ingested} normas nuevas, ${totalAlready} ya al día y ${report.total_chunks_indexed} secciones agregadas.`
      );
      await loadDocuments();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo completar la sincronización de portales oficiales.");
    } finally {
      setSyncing(false);
    }
  }

  return (
    <section className="page-scroll">
      <div className="page-header">
        <h2>Biblioteca Normativa</h2>
        <p>
          Sube archivos en un clic (clasificación automática de norma, fuente, vigencia y nivel 1–5) o sincroniza directamente los 7 portales oficiales peruanos.
        </p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div className="card">
        <h3>Sincronización de 7 Portales Oficiales</h3>
        <div className="sources-grid">
          {OFFICIAL_SOURCES.map((src) => {
            const stat = syncReport?.sources.find((s) => s.source_name === src.key);
            return (
              <div key={src.key} className="source-tile">
                <strong>{src.name}</strong>
                <span>{src.url}</span>
                <span>{src.desc}</span>
                {stat && (
                  <span className="badge badge-emerald" style={{ marginTop: 6, width: "fit-content" }}>
                    {stat.ingested > 0
                      ? `+${stat.ingested} nuevas · ${stat.chunks_indexed} secciones`
                      : stat.skipped_duplicates > 0
                        ? `✓ ${stat.skipped_duplicates} al día`
                        : "Sin novedades nuevas"}
                  </span>
                )}
              </div>
            );
          })}
        </div>
        <button
          type="button"
          className="btn btn-navy"
          onClick={() => void handleSyncOfficial()}
          disabled={syncing}
        >
          {syncing ? "Sincronizando los 7 portales oficiales..." : "Sincronizar 7 portales oficiales"}
        </button>
      </div>

      <div className="card">
        <h3>Carga Rápida de Documentos</h3>
        <div
          className={`dropzone ${dragging ? "dragging" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.txt,.md"
            multiple
            style={{ display: "none" }}
            onChange={(e) => void processFiles(e.target.files)}
          />
          <div className="dropzone-icon">
            <UploadCloudIcon size={30} />
          </div>
          <p className="dropzone-title">
            {uploading
              ? "Leyendo documento, clasificando norma y guardando en la biblioteca..."
              : "Arrastra y suelta tus archivos PDF o TXT aquí, o haz clic para seleccionar"}
          </p>
          <p className="dropzone-sub">
            El sistema identifica automáticamente el número de norma, fuente, fecha de vigencia y nivel jerárquico (1 a 5).
          </p>
        </div>

        <div style={{ display: "flex", gap: 10, marginTop: 14, flexWrap: "wrap" }}>
          <input
            type="url"
            placeholder="O pega aquí una URL oficial (HTML o PDF de SUNAT, El Peruano, MEF, Gob.pe, SBS)..."
            value={importUrl}
            onChange={(e) => setImportUrl(e.target.value)}
            style={{
              flex: 1,
              minWidth: 260,
              border: "1px solid var(--border-strong)",
              borderRadius: 10,
              padding: "10px 14px",
              background: "var(--surface)",
              color: "var(--text-primary)",
              fontSize: 13.5
            }}
          />
          <button
            type="button"
            className="btn btn-navy"
            onClick={() => void handleImportUrl()}
            disabled={importingUrl || !importUrl.trim()}
          >
            {importingUrl ? "Importando enlace..." : "Importar URL"}
          </button>
        </div>

        <button
          type="button"
          className="advanced-toggle"
          onClick={() => setShowAdvanced((prev) => !prev)}
        >
          {showAdvanced ? "Ocultar ajustes manuales" : "Ajustar clasificación manualmente (opcional)"}
        </button>

        {showAdvanced && (
          <div className="form-grid" style={{ marginTop: 12, marginBottom: 0 }}>
            <div className="field">
              <label htmlFor="adv-norm">Número de Norma (opcional)</label>
              <input
                id="adv-norm"
                type="text"
                placeholder="Ej. D.S. 055-99-EF"
                value={overrideNorm}
                onChange={(e) => setOverrideNorm(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="adv-level">Nivel Jerárquico (opcional)</label>
              <select
                id="adv-level"
                value={overrideLevel}
                onChange={(e) => setOverrideLevel(e.target.value)}
              >
                <option value="">Automático</option>
                <option value="1">1 - Norma vigente</option>
                <option value="2">2 - Informe / Oficio SUNAT</option>
                <option value="3">3 - RTF Observancia Obligatoria</option>
                <option value="4">4 - Otras RTF / Casaciones</option>
                <option value="5">5 - Señal especialista (no citable)</option>
              </select>
            </div>
          </div>
        )}
      </div>

      <div className="card">
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, marginBottom: 12 }}>
          <h3 style={{ margin: 0 }}>
            Normas Registradas ({loadingDocs ? "..." : documents.length})
          </h3>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => void loadDocuments()}
            disabled={loadingDocs}
          >
            {loadingDocs ? "Cargando..." : "Actualizar lista"}
          </button>
        </div>
        {loadingDocs ? (
          <p className="chunk-body">Cargando normas oficiales registradas en la biblioteca...</p>
        ) : documents.length === 0 ? (
          <p className="chunk-body">
            Aún no hay normas cargadas. Presiona "Sincronizar 7 portales oficiales" o arrastra un PDF arriba.
          </p>
        ) : (
          <div className="table-responsive">
            <table className="table">
              <thead>
                <tr>
                  <th>Norma</th>
                  <th>Título</th>
                  <th>Jerarquía</th>
                  <th>Fuente</th>
                  <th>Vigencia</th>
                </tr>
              </thead>
              <tbody>
                {documents.map((doc) => (
                  <tr key={doc.id}>
                    <td><strong>{doc.norm_number}</strong></td>
                    <td>{doc.title}</td>
                    <td>
                      <span className={`badge ${doc.hierarchy_level === 5 ? "badge-amber" : "badge-emerald"}`}>
                        {HIERARCHY_LABELS[doc.hierarchy_level] ?? `Nivel ${doc.hierarchy_level}`}
                      </span>
                    </td>
                    <td>{doc.source_name}</td>
                    <td>{doc.effective_from ?? "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
