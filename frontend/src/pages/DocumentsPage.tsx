import { type DragEvent, useEffect, useMemo, useRef, useState } from "react";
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
  5: "Nivel 5 · Señal especialista"
};

const SOURCE_DISPLAY_LABELS: Record<string, string> = {
  sunat: "SUNAT",
  el_peruano: "El Peruano",
  congreso: "Congreso",
  gob_pe_congreso: "Congreso (Gob.pe)",
  tribunal_fiscal_gob: "Tribunal Fiscal (Gob.pe)",
  tribunal_fiscal_mef: "Tribunal Fiscal (MEF)",
  sbs: "SBS",
  bateria_ff: "Batería Verificada FF",
  accountant_upload: "Carga Manual"
};

const OFFICIAL_SOURCES = [
  { key: "sunat", name: "SUNAT", url: "sunat.gob.pe", href: "https://www.sunat.gob.pe/", desc: "TUO IGV/Renta, informes y resoluciones" },
  { key: "el_peruano", name: "El Peruano", url: "elperuano.pe", href: "https://elperuano.pe/normaslegales", desc: "Normas Legales tributarias y MEF" },
  { key: "congreso", name: "Congreso", url: "congreso.gob.pe", href: "https://www.congreso.gob.pe/", desc: "Archivo Digital de la Legislación" },
  { key: "gob_pe_congreso", name: "Gob.pe Congreso", url: "gob.pe/congreso", href: "https://www.gob.pe/congreso-de-la-republica", desc: "Publicaciones legislativas vigentes" },
  { key: "tribunal_fiscal_gob", name: "Tribunal Fiscal (Gob.pe)", url: "gob.pe/72915", href: "https://www.gob.pe/72915-ministerio-de-economia-y-finanzas-portal-del-tribunal-fiscal", desc: "Portal oficial del Tribunal Fiscal" },
  { key: "tribunal_fiscal_mef", name: "Tribunal Fiscal (MEF)", url: "mef.gob.pe", href: "https://www.mef.gob.pe/es/?option=com_content&view=category&id=665&Itemid=100145&lang=es", desc: "Jurisprudencia y resoluciones RTF" },
  { key: "sbs", name: "SBS", url: "sbs.gob.pe", href: "https://www.sbs.gob.pe/", desc: "Tipos de cambio y normativa financiera" }
];

const PAGE_SIZE = 20;

function formatSourceLabel(raw: string): string {
  return SOURCE_DISPLAY_LABELS[raw] ?? raw.replace(/_/g, " ");
}

export function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentListItemDto[]>([]);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [sourceFilter, setSourceFilter] = useState("all");
  const [levelFilter, setLevelFilter] = useState("all");
  const [page, setPage] = useState(1);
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

  const availableSources = useMemo(() => {
    const unique = Array.from(new Set(documents.map((d) => d.source_name))).sort();
    return unique;
  }, [documents]);

  const filteredDocs = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return documents.filter((doc) => {
      if (sourceFilter !== "all" && doc.source_name !== sourceFilter) {
        return false;
      }
      if (levelFilter !== "all" && String(doc.hierarchy_level) !== levelFilter) {
        return false;
      }
      if (q) {
        const hay = `${doc.norm_number} ${doc.title} ${formatSourceLabel(doc.source_name)}`.toLowerCase();
        if (!hay.includes(q)) {
          return false;
        }
      }
      return true;
    });
  }, [documents, searchQuery, sourceFilter, levelFilter]);

  const totalPages = Math.max(1, Math.ceil(filteredDocs.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const paginatedDocs = filteredDocs.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  useEffect(() => {
    setPage(1);
  }, [searchQuery, sourceFilter, levelFilter]);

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
        <div className="sources-grid sources-grid-balanced">
          {OFFICIAL_SOURCES.map((src) => {
            const stat = syncReport?.sources.find((s) => s.source_name === src.key);
            return (
              <a
                key={src.key}
                href={src.href}
                target="_blank"
                rel="noopener noreferrer"
                className="source-tile source-tile-link"
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                  <strong>{src.name}</strong>
                  <span style={{ fontSize: 11, opacity: 0.7 }}>↗</span>
                </div>
                <span>{src.url}</span>
                <span>{src.desc}</span>
                {stat && (
                  <span className="badge badge-emerald nowrap-badge" style={{ marginTop: 6, width: "fit-content" }}>
                    {stat.ingested > 0
                      ? `+${stat.ingested} nuevas · ${stat.chunks_indexed} secciones`
                      : stat.skipped_duplicates > 0
                        ? `✓ ${stat.skipped_duplicates} al día`
                        : "Sin novedades nuevas"}
                  </span>
                )}
              </a>
            );
          })}
          <div className="source-tile source-tile-summary">
            <strong>Estado de Biblioteca</strong>
            <span className="summary-metric">{loadingDocs ? "..." : documents.length} normas</span>
            <span>Sincronización automática diaria 7:00 a. m. (hora Perú)</span>
          </div>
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
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, marginBottom: 14, flexWrap: "wrap" }}>
          <h3 style={{ margin: 0 }}>
            Normas Registradas ({loadingDocs ? "..." : `${filteredDocs.length} de ${documents.length}`})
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

        <div className="filter-toolbar">
          <input
            type="search"
            className="filter-search-input"
            placeholder="Buscar por número de norma o título (ej. 179-2004, IGV, 133-2013)..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
          <select
            className="filter-select"
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            aria-label="Filtrar por fuente"
          >
            <option value="all">Todas las fuentes</option>
            {availableSources.map((src) => (
              <option key={src} value={src}>
                {formatSourceLabel(src)}
              </option>
            ))}
          </select>
          <select
            className="filter-select"
            value={levelFilter}
            onChange={(e) => setLevelFilter(e.target.value)}
            aria-label="Filtrar por nivel jerárquico"
          >
            <option value="all">Todos los niveles</option>
            <option value="1">Nivel 1 · Norma vigente</option>
            <option value="2">Nivel 2 · Informe / Oficio SUNAT</option>
            <option value="3">Nivel 3 · RTF Observancia Obligatoria</option>
            <option value="4">Nivel 4 · Otras RTF / Casaciones</option>
            <option value="5">Nivel 5 · Señal especialista</option>
          </select>
        </div>

        {loadingDocs ? (
          <p className="chunk-body">Cargando normas oficiales registradas en la biblioteca...</p>
        ) : filteredDocs.length === 0 ? (
          <p className="chunk-body">
            {documents.length === 0
              ? 'Aún no hay normas cargadas. Presiona "Sincronizar 7 portales oficiales" o arrastra un PDF arriba.'
              : "No hay normas que coincidan con el filtro aplicado."}
          </p>
        ) : (
          <>
            <div className="table-responsive">
              <table className="table">
                <thead>
                  <tr>
                    <th>Norma</th>
                    <th>Título</th>
                    <th>Jerarquía</th>
                    <th>Fuente</th>
                    <th>Enlace</th>
                  </tr>
                </thead>
                <tbody>
                  {paginatedDocs.map((doc) => (
                    <tr key={doc.id}>
                      <td><strong>{doc.norm_number}</strong></td>
                      <td>{doc.title}</td>
                      <td>
                        <span className={`badge nowrap-badge ${doc.hierarchy_level === 5 ? "badge-amber" : "badge-emerald"}`}>
                          {HIERARCHY_LABELS[doc.hierarchy_level] ?? `Nivel ${doc.hierarchy_level}`}
                        </span>
                      </td>
                      <td className="nowrap-cell">{formatSourceLabel(doc.source_name)}</td>
                      <td className="nowrap-cell">
                        {doc.source_url ? (
                          <a
                            href={doc.source_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            style={{ color: "var(--accent-bright)", fontWeight: 600, textDecoration: "underline", fontSize: 12.5 }}
                          >
                            Abrir ↗
                          </a>
                        ) : (
                          <span style={{ opacity: 0.5 }}>—</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {totalPages > 1 && (
              <div className="pagination-bar">
                <span className="pagination-info">
                  Mostrando {(safePage - 1) * PAGE_SIZE + 1}–{Math.min(safePage * PAGE_SIZE, filteredDocs.length)} de {filteredDocs.length}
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
            )}
          </>
        )}
      </div>
    </section>
  );
}
