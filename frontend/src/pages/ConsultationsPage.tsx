import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from "react";
import { askTaxConsultation, submitCurationFeedback } from "../api/client";
import { useAppAuth } from "../auth/AuthBridge";
import { BrandMarkIcon, CopyIcon, SendIcon } from "../components/Icons";
import type { ConsultationResponseDto, NormativeChunkDto } from "../types/api";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  consultationId?: string;
  adapterVersion?: string;
  insufficientEvidence?: boolean;
  chunks?: NormativeChunkDto[];
  reviewState?: "approved" | "edited";
}

interface ChatThread {
  id: string;
  title: string;
  updatedAt: string;
  messages: ChatMessage[];
}

type MobilePane = "history" | "chat" | "evidence";

const SAMPLE_QUESTIONS = [
  "¿Cuál es la tasa general del IGV aplicable en el FV 621 y su base legal?",
  "¿En qué orden se imputan el saldo a favor de Renta (303) y el ITAN (328)?",
  "SUNAT me propone en el RCE una factura que no reconozco como compra de la empresa. ¿La elimino?",
  "¿Cómo se amarra el pago del FV 1662 código 1041 con el crédito fiscal del FV 621?"
];

const URL_SPLIT_PATTERN = /(https?:\/\/[^\s<>"']+)/g;

function renderTextWithLinks(text: string) {
  const parts = text.split(URL_SPLIT_PATTERN);
  return parts.map((part, idx) => {
    if (part.startsWith("http://") || part.startsWith("https://")) {
      const cleanHref = part.replace(/[.,;:)\]]+$/, "");
      const trailing = part.slice(cleanHref.length);
      return (
        <span key={`${cleanHref}-${idx}`}>
          <a
            href={cleanHref}
            target="_blank"
            rel="noopener noreferrer"
            style={{ color: "var(--accent-bright)", textDecoration: "underline", wordBreak: "break-all" }}
          >
            {cleanHref}
          </a>
          {trailing}
        </span>
      );
    }
    return <span key={idx}>{part}</span>;
  });
}

function createEmptyThread(): ChatThread {
  return {
    id: `t-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    title: "Nueva consulta",
    updatedAt: new Date().toISOString(),
    messages: []
  };
}

function loadThreads(storageKey: string): ChatThread[] {
  try {
    const raw = window.localStorage.getItem(storageKey);
    if (!raw) {
      return [createEmptyThread()];
    }
    const parsed = JSON.parse(raw);
    if (Array.isArray(parsed) && parsed.length > 0) {
      return parsed;
    }
  } catch {
  }
  return [createEmptyThread()];
}

export function ConsultationsPage() {
  const { user } = useAppAuth();
  const canCurate =
    user?.role === "superadmin" || user?.role === "supervisor" || user?.role === "ingesta";
  const isFinalApprover = user?.role === "superadmin" || user?.role === "supervisor";
  const storageKey = `tax_con_fe_threads_${user?.id ?? "default"}`;

  const [threads, setThreads] = useState<ChatThread[]>(() => loadThreads(storageKey));
  const [activeThreadId, setActiveThreadId] = useState<string>(() => loadThreads(storageKey)[0].id);
  const [selectedMessageId, setSelectedMessageId] = useState<string | null>(null);
  const [mobilePane, setMobilePane] = useState<MobilePane>("chat");
  const [question, setQuestion] = useState("");
  const [historyOpen, setHistoryOpen] = useState(true);
  const [evidenceOpen, setEvidenceOpen] = useState(true);
  const [historyWidth, setHistoryWidth] = useState(230);
  const [evidenceWidth, setEvidenceWidth] = useState(340);
  const [resizingSide, setResizingSide] = useState<"history" | "evidence" | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [editingMsgId, setEditingMsgId] = useState<string | null>(null);
  const [editDraft, setEditDraft] = useState("");
  const [editBasis, setEditBasis] = useState("");
  const [savingReviewId, setSavingReviewId] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const workspaceRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!resizingSide) {
      return;
    }
    function handleMouseMove(e: MouseEvent) {
      if (!workspaceRef.current) {
        return;
      }
      const rect = workspaceRef.current.getBoundingClientRect();
      if (resizingSide === "history") {
        const next = Math.min(360, Math.max(170, Math.round(e.clientX - rect.left)));
        setHistoryWidth(next);
      } else {
        const next = Math.min(520, Math.max(240, Math.round(rect.right - e.clientX)));
        setEvidenceWidth(next);
      }
    }
    function handleMouseUp() {
      setResizingSide(null);
    }
    window.addEventListener("mousemove", handleMouseMove);
    window.addEventListener("mouseup", handleMouseUp);
    return () => {
      window.removeEventListener("mousemove", handleMouseMove);
      window.removeEventListener("mouseup", handleMouseUp);
    };
  }, [resizingSide]);

  useEffect(() => {
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(threads.slice(0, 25)));
    } catch {
    }
  }, [threads, storageKey]);

  const activeThread = threads.find((t) => t.id === activeThreadId) ?? threads[0];
  const messages = activeThread?.messages ?? [];

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages.length, loading, activeThreadId]);

  function handleNewThread() {
    const fresh = createEmptyThread();
    setThreads((prev) => [fresh, ...prev]);
    setActiveThreadId(fresh.id);
    setSelectedMessageId(null);
    setEditingMsgId(null);
    setError(null);
    setMobilePane("chat");
  }

  function handleDeleteThread(threadId: string) {
    setThreads((prev) => {
      const remaining = prev.filter((t) => t.id !== threadId);
      if (remaining.length === 0) {
        const fresh = createEmptyThread();
        setActiveThreadId(fresh.id);
        return [fresh];
      }
      if (threadId === activeThreadId) {
        setActiveThreadId(remaining[0].id);
      }
      return remaining;
    });
  }

  function appendToActiveThread(newMsg: ChatMessage, titleCandidate?: string) {
    setThreads((prev) =>
      prev.map((thread) => {
        if (thread.id !== activeThread.id) {
          return thread;
        }
        const nextTitle =
          thread.messages.length === 0 && titleCandidate
            ? titleCandidate.slice(0, 48)
            : thread.title;
        return {
          ...thread,
          title: nextTitle,
          updatedAt: new Date().toISOString(),
          messages: [...thread.messages, newMsg]
        };
      })
    );
  }

  function markMessageReviewed(msgId: string, reviewState: "approved" | "edited", updatedText?: string) {
    setThreads((prev) =>
      prev.map((thread) => {
        if (thread.id !== activeThread.id) {
          return thread;
        }
        return {
          ...thread,
          messages: thread.messages.map((m) =>
            m.id === msgId
              ? { ...m, reviewState, text: updatedText ?? m.text }
              : m
          )
        };
      })
    );
  }

  async function sendQuestion(promptText: string) {
    const trimmed = promptText.trim();
    if (!trimmed || loading) {
      return;
    }
    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      text: trimmed
    };
    appendToActiveThread(userMsg, trimmed);
    setQuestion("");
    setLoading(true);
    setError(null);

    try {
      const response: ConsultationResponseDto = await askTaxConsultation({
        question: trimmed,
        top_k: 2
      });
      const assistantId = `a-${Date.now()}`;
      const assistantMsg: ChatMessage = {
        id: assistantId,
        role: "assistant",
        text: response.answer,
        consultationId: response.consultation_id,
        adapterVersion: response.adapter_version,
        insufficientEvidence: response.insufficient_evidence,
        chunks: response.retrieved_chunks
      };
      appendToActiveThread(assistantMsg);
      setSelectedMessageId(assistantId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo completar la consulta en este momento.");
    } finally {
      setLoading(false);
    }
  }

  async function handleCopyWithCitations(msg: ChatMessage, idx: number) {
    const previousUser = messages[idx - 1]?.role === "user" ? messages[idx - 1].text : "";
    const norms = Array.from(
      new Set(
        (msg.chunks ?? []).map(
          (c) => `Nivel ${c.hierarchy_level} - ${c.norm_number}${c.article_ref ? ` (${c.article_ref})` : ""}`
        )
      )
    );
    const formatted = [
      previousUser ? `Consulta: ${previousUser}` : "",
      `Orientación Tributaria:\n${msg.text}`,
      norms.length > 0 ? `Base Legal Consultada:\n- ${norms.join("\n- ")}` : "",
      "Generado con Tax Con Fe (sujeto a revisión del contador responsable)."
    ]
      .filter(Boolean)
      .join("\n\n");

    try {
      await navigator.clipboard.writeText(formatted);
      setCopiedId(msg.id);
      window.setTimeout(() => setCopiedId((curr) => (curr === msg.id ? null : curr)), 2200);
    } catch {
      setError("No se pudo copiar al portapapeles.");
    }
  }

  async function handleQuickApprove(msg: ChatMessage) {
    if (!msg.consultationId || savingReviewId) {
      return;
    }
    setSavingReviewId(msg.id);
    setError(null);
    try {
      const legalBasis = Array.from(new Set((msg.chunks ?? []).map((c) => c.norm_number)));
      await submitCurationFeedback({
        consultation_id: msg.consultationId,
        action: "approve",
        verified_legal_basis: legalBasis,
        reviewer_user_id: user?.email || user?.name || "contador_revisor",
        reviewer_role: user?.role ?? "ingesta"
      });
      markMessageReviewed(msg.id, "approved");
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo aprobar la respuesta.");
    } finally {
      setSavingReviewId(null);
    }
  }

  function startInlineEdit(msg: ChatMessage) {
    setEditingMsgId(msg.id);
    setEditDraft(msg.text);
    const defaultBasis = Array.from(new Set((msg.chunks ?? []).map((c) => c.norm_number))).join(", ");
    setEditBasis(defaultBasis);
  }

  async function handleSaveInlineEdit(msg: ChatMessage) {
    if (!msg.consultationId || !editDraft.trim() || savingReviewId) {
      return;
    }
    setSavingReviewId(msg.id);
    setError(null);
    try {
      const legalBasis = editBasis
        .split(",")
        .map((x) => x.trim())
        .filter(Boolean);
      await submitCurationFeedback({
        consultation_id: msg.consultationId,
        action: "edit",
        curated_response: editDraft.trim(),
        verified_legal_basis: legalBasis,
        reviewer_user_id: user?.email || user?.name || "contador_revisor",
        reviewer_role: user?.role ?? "ingesta"
      });
      markMessageReviewed(msg.id, "edited", editDraft.trim());
      setEditingMsgId(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo guardar la corrección.");
    } finally {
      setSavingReviewId(null);
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    void sendQuestion(question);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void sendQuestion(question);
    }
  }

  const activeAssistantMsg =
    messages.find((m) => m.id === selectedMessageId && m.role === "assistant") ??
    [...messages].reverse().find((m) => m.role === "assistant") ??
    null;

  return (
    <div className="chat-shell-root">
      <div className="mobile-pane-switcher">
        <button
          type="button"
          className={mobilePane === "history" ? "active" : ""}
          onClick={() => setMobilePane("history")}
        >
          Historial ({threads.length})
        </button>
        <button
          type="button"
          className={mobilePane === "chat" ? "active" : ""}
          onClick={() => setMobilePane("chat")}
        >
          Chat
        </button>
        <button
          type="button"
          className={mobilePane === "evidence" ? "active" : ""}
          onClick={() => setMobilePane("evidence")}
        >
          Respaldo ({activeAssistantMsg?.chunks?.length ?? 0})
        </button>
      </div>

      <div
        ref={workspaceRef}
        className={`chat-workspace-with-history ${resizingSide ? "is-resizing" : ""}`}
        style={{
          gridTemplateColumns: `${historyOpen ? `${historyWidth}px 6px ` : ""}minmax(0, 1fr)${evidenceOpen ? ` 6px ${evidenceWidth}px` : ""}`
        }}
      >
        {historyOpen && (
          <>
            <aside className={`history-rail ${mobilePane === "history" ? "mobile-show" : ""}`}>
              <div className="history-header">
                <strong>Historial</strong>
                <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                  <button type="button" className="btn btn-primary btn-xs" onClick={handleNewThread}>
                    + Nueva
                  </button>
                  <button
                    type="button"
                    className="pane-toggle-btn"
                    title="Ocultar historial"
                    onClick={() => setHistoryOpen(false)}
                  >
                    «
                  </button>
                </div>
              </div>
              <div className="history-list">
                {threads.map((thread) => (
                  <div
                    key={thread.id}
                    className={`history-item ${thread.id === activeThread.id ? "active" : ""}`}
                  >
                    <button
                      type="button"
                      className="history-select"
                      onClick={() => {
                        setActiveThreadId(thread.id);
                        setSelectedMessageId(null);
                        setEditingMsgId(null);
                        setMobilePane("chat");
                      }}
                    >
                      <span>{thread.title}</span>
                      <small>{thread.messages.length} mensajes</small>
                    </button>
                    <button
                      type="button"
                      className="history-delete"
                      title="Eliminar conversación"
                      onClick={() => handleDeleteThread(thread.id)}
                    >
                      ×
                    </button>
                  </div>
                ))}
              </div>
            </aside>
            <div
              className={`pane-resizer ${resizingSide === "history" ? "active" : ""}`}
              onMouseDown={() => setResizingSide("history")}
              title="Arrastra para ajustar ancho del historial"
            />
          </>
        )}

        <section className={`chat-column ${mobilePane === "chat" ? "mobile-show" : ""}`}>
          <header className="chat-topbar">
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              {!historyOpen && (
                <button
                  type="button"
                  className="pane-toggle-btn"
                  title="Mostrar historial"
                  onClick={() => setHistoryOpen(true)}
                >
                  »
                </button>
              )}
              <div>
                <h2>Consultas Tributarias</h2>
                <p>Orientador normativo Perú · Respaldo legal verificable · Sin citas inventadas</p>
              </div>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <span className="badge badge-emerald">Respaldo semántico · 2 fuentes</span>
              {!evidenceOpen && (
                <button
                  type="button"
                  className="pane-toggle-btn"
                  title="Mostrar respaldo normativo"
                  onClick={() => setEvidenceOpen(true)}
                >
                  «
                </button>
              )}
            </div>
          </header>

          <div className="chat-scroll-area" ref={scrollRef}>
            {error && <div className="alert alert-error">{error}</div>}

            {messages.length === 0 ? (
              <div className="chat-empty animate-fade-up">
                <div className="empty-emblem">
                  <BrandMarkIcon size={44} />
                </div>
                <h3>Consulta tributaria con respaldo normativo</h3>
                <p>
                  Escribe una pregunta sobre FV 621, FV 617, SIRE, IGV, Renta o convenios CDI. Tax Con Fe revisa
                  las normas oficiales vigentes (Niveles 1 a 4) y te muestra los artículos exactos en paralelo.
                </p>
                <div className="prompt-chips">
                  {SAMPLE_QUESTIONS.map((sample) => (
                    <button
                      key={sample}
                      type="button"
                      className="prompt-chip"
                      onClick={() => void sendQuestion(sample)}
                    >
                      {sample}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg, idx) => (
                <div
                  key={msg.id}
                  className={`msg-row ${msg.role} ${activeAssistantMsg?.id === msg.id ? "selected" : ""} animate-fade-up`}
                >
                  <div className="msg-label">
                    <span>{msg.role === "user" ? user?.name || "Contador" : "Tax Con Fe · Asistente Tributario"}</span>
                    {msg.adapterVersion && <span className="badge badge-emerald">Versión {msg.adapterVersion}</span>}
                    {msg.insufficientEvidence && <span className="badge badge-amber">Evidencia insuficiente</span>}
                    {msg.reviewState === "approved" && (
                      <span className="badge badge-emerald">
                        {isFinalApprover ? "Aprobada para entrenamiento" : "Enviada a Supervisor"}
                      </span>
                    )}
                    {msg.reviewState === "edited" && (
                      <span className="badge badge-emerald">
                        {isFinalApprover ? "Corregida y aprobada" : "Corregida · Enviada a Supervisor"}
                      </span>
                    )}
                  </div>
                  <div className="msg-bubble">{renderTextWithLinks(msg.text)}</div>

                  {msg.role === "assistant" && (
                    <div className="msg-meta">
                      <button
                        type="button"
                        className="btn btn-ghost"
                        onClick={() => void handleCopyWithCitations(msg, idx)}
                      >
                        <CopyIcon size={13} />
                        <span>{copiedId === msg.id ? "Copiado con base legal" : "Copiar con base legal"}</span>
                      </button>
                      {canCurate && msg.consultationId && !msg.reviewState && (
                        <>
                          <button
                            type="button"
                            className="btn btn-ghost"
                            disabled={savingReviewId === msg.id}
                            onClick={() => void handleQuickApprove(msg)}
                          >
                            {isFinalApprover ? "Aprobar" : "Enviar a Supervisor"}
                          </button>
                          <button
                            type="button"
                            className="btn btn-ghost"
                            onClick={() => startInlineEdit(msg)}
                          >
                            Corregir
                          </button>
                        </>
                      )}
                      <button
                        type="button"
                        className="btn btn-ghost"
                        onClick={() => {
                          setSelectedMessageId(msg.id);
                          setMobilePane("evidence");
                        }}
                      >
                        Ver respaldo ({msg.chunks?.length ?? 0})
                      </button>
                    </div>
                  )}

                  {editingMsgId === msg.id && (
                    <div className="inline-edit-box">
                      <label>Corrige la respuesta para afinar el criterio:</label>
                      <textarea
                        rows={3}
                        value={editDraft}
                        onChange={(e) => setEditDraft(e.target.value)}
                      />
                      <input
                        type="text"
                        placeholder="Base legal verificada (ej. D.S. 122-94-EF Art. 55)"
                        value={editBasis}
                        onChange={(e) => setEditBasis(e.target.value)}
                      />
                      <div className="actions-row" style={{ marginTop: 8 }}>
                        <button
                          type="button"
                          className="btn btn-primary btn-xs"
                          disabled={savingReviewId === msg.id}
                          onClick={() => void handleSaveInlineEdit(msg)}
                        >
                          Guardar corrección
                        </button>
                        <button
                          type="button"
                          className="btn btn-secondary btn-xs"
                          onClick={() => setEditingMsgId(null)}
                        >
                          Cancelar
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              ))
            )}

            {loading && (
              <div className="msg-row assistant">
                <div className="msg-label">Tax Con Fe · Asistente Tributario</div>
                <div className="msg-bubble typing-bubble">
                  <span>Consultando normativa oficial</span>
                  <span className="typing-dots" aria-hidden="true">
                    <i />
                    <i />
                    <i />
                  </span>
                </div>
              </div>
            )}
          </div>

          <form className="chat-composer" onSubmit={handleSubmit}>
            <div className="composer-box">
              <textarea
                rows={2}
                placeholder="Escribe tu consulta sobre FV 621, FV 617, IGV, Renta o SIRE..."
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={handleKeyDown}
                disabled={loading}
              />
              <button
                type="submit"
                className="composer-send-btn"
                disabled={loading || !question.trim()}
                aria-label="Enviar consulta"
              >
                <SendIcon size={17} />
                <span>{loading ? "Consultando" : "Enviar"}</span>
              </button>
            </div>
            <p className="composer-hint">
              Enter para enviar · Shift+Enter para nueva línea · Solo se citan normas oficiales (Niveles 1 a 4).
            </p>
          </form>
        </section>

        {evidenceOpen && (
          <>
            <div
              className={`pane-resizer ${resizingSide === "evidence" ? "active" : ""}`}
              onMouseDown={() => setResizingSide("evidence")}
              title="Arrastra para ajustar ancho del respaldo normativo"
            />
            <aside className={`evidence-column ${mobilePane === "evidence" ? "mobile-show" : ""}`}>
              <header className="evidence-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
                <div>
                  <h3>Respaldo Normativo</h3>
                  <p>
                    {activeAssistantMsg
                      ? `${activeAssistantMsg.chunks?.length ?? 0} extractos semánticos de la consulta`
                      : "Máximo 2 extractos verificados (Niveles 1 a 4)"}
                  </p>
                </div>
                <button
                  type="button"
                  className="pane-toggle-btn"
                  title="Ocultar respaldo normativo"
                  onClick={() => setEvidenceOpen(false)}
                >
                  »
                </button>
              </header>

              <div className="evidence-scroll">
                {!activeAssistantMsg ? (
                  <p className="chunk-body">
                    Realiza una consulta en el chat para visualizar en paralelo los 2 artículos más relevantes que sustentan la respuesta.
                  </p>
                ) : !activeAssistantMsg.chunks || activeAssistantMsg.chunks.length === 0 ? (
                  <div className="alert alert-warning">
                    No se encontraron normas citables para esta consulta. Carga la norma correspondiente en
                    Biblioteca Normativa o sincroniza los portales oficiales.
                  </div>
                ) : (
                  activeAssistantMsg.chunks.map((chunk) => (
                    <article key={chunk.chunk_id ?? chunk.chunk_index} className="chunk-card">
                      <div className="chunk-meta">
                        <span className="badge badge-emerald">Nivel {chunk.hierarchy_level}</span>
                        <strong>{chunk.norm_number}</strong>
                        {chunk.article_ref && <span className="badge">{chunk.article_ref}</span>}
                      </div>
                      <div className="chunk-body">{chunk.content}</div>
                      {chunk.source_url && (
                        <a
                          href={chunk.source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          style={{
                            display: "inline-block",
                            marginTop: 8,
                            fontSize: 12,
                            fontWeight: 600,
                            color: "var(--accent-bright)",
                            textDecoration: "underline"
                          }}
                        >
                          Abrir fuente oficial ↗
                        </a>
                      )}
                    </article>
                  ))
                )}
              </div>
            </aside>
          </>
        )}
      </div>
    </div>
  );
}
