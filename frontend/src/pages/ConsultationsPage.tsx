import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from "react";
import { askTaxConsultation } from "../api/client";
import type { ConsultationResponseDto, NormativeChunkDto } from "../types/api";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  consultationId?: string;
  adapterVersion?: string;
  insufficientEvidence?: boolean;
  chunks?: NormativeChunkDto[];
}

const SAMPLE_QUESTIONS = [
  "¿Cuál es la tasa general del IGV aplicable en el FV 621 y su base legal?",
  "¿En qué orden se imputan el saldo a favor de Renta (303) y el ITAN (328)?",
  "¿Cómo se amarra el pago del FV 1662 código 1041 con el crédito fiscal del FV 621?",
  "¿Qué criterios aplican para retenciones a no domiciliados en el FV 617?"
];

export function ConsultationsPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [selectedMessageId, setSelectedMessageId] = useState<string | null>(null);
  const [question, setQuestion] = useState("");
  const [topK, setTopK] = useState(4);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, loading]);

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
    setMessages((prev) => [...prev, userMsg]);
    setQuestion("");
    setLoading(true);
    setError(null);

    try {
      const response: ConsultationResponseDto = await askTaxConsultation({
        question: trimmed,
        top_k: topK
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
      setMessages((prev) => [...prev, assistantMsg]);
      setSelectedMessageId(assistantId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error al consultar el modelo");
    } finally {
      setLoading(false);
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
    <div className="chat-workspace">
      <section className="chat-column">
        <header className="chat-topbar">
          <div>
            <h2>Consola de Consultas Tributarias</h2>
            <p>Orientador normativo Perú · Cero citas inventadas · Registro automático en Curaduría HITL</p>
          </div>
          <label className="topk-control">
            <span>Fragmentos</span>
            <select value={topK} onChange={(e) => setTopK(Number(e.target.value))}>
              <option value={3}>Top 3</option>
              <option value={4}>Top 4</option>
              <option value={6}>Top 6</option>
            </select>
          </label>
        </header>

        <div className="chat-scroll-area" ref={scrollRef}>
          {error && <div className="alert alert-error">{error}</div>}

          {messages.length === 0 ? (
            <div className="chat-empty">
              <h3>Consulta tributaria con respaldo normativo</h3>
              <p>
                Escribe una pregunta sobre FV 621, FV 617, IGV, Renta o retenciones. El motor recupera
                fragmentos citables (niveles 1 a 4) desde Supabase y genera la respuesta con tu modelo PyTorch local.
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
            messages.map((msg) => (
              <div
                key={msg.id}
                className={`msg-row ${msg.role} ${activeAssistantMsg?.id === msg.id ? "selected" : ""}`}
              >
                <div className="msg-label">
                  <span>{msg.role === "user" ? "Contador" : "tax_con_fe · IA Tributaria"}</span>
                  {msg.adapterVersion && <span className="badge badge-emerald">{msg.adapterVersion}</span>}
                  {msg.insufficientEvidence && <span className="badge badge-amber">Evidencia insuficiente</span>}
                </div>
                <div className="msg-bubble">{msg.text}</div>
                {msg.role === "assistant" && (
                  <div className="msg-meta">
                    <span className="badge">
                      {msg.chunks?.length ?? 0} fuentes recuperadas
                    </span>
                    {msg.consultationId && (
                      <span className="badge">HITL #{msg.consultationId.slice(0, 8)}</span>
                    )}
                    <button
                      type="button"
                      className="btn btn-ghost"
                      onClick={() => setSelectedMessageId(msg.id)}
                    >
                      Ver evidencia en panel derecho
                    </button>
                  </div>
                )}
              </div>
            ))
          )}

          {loading && (
            <div className="msg-row assistant">
              <div className="msg-label">tax_con_fe · IA Tributaria</div>
              <div className="msg-bubble">Recuperando normativa en Supabase y generando respuesta en GPU local...</div>
            </div>
          )}
        </div>

        <form className="chat-composer" onSubmit={handleSubmit}>
          <div className="composer-box">
            <textarea
              rows={2}
              placeholder="Escribe tu consulta tributaria (Enter para enviar, Shift+Enter para salto de línea)..."
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={loading}
            />
            <button type="submit" className="btn btn-primary" disabled={loading || !question.trim()}>
              {loading ? "Consultando..." : "Enviar"}
            </button>
          </div>
          <p className="composer-hint">
            Solo se citan fuentes de Niveles 1 a 4. Las respuestas se envían automáticamente a Curaduría HITL.
          </p>
        </form>
      </section>

      <aside className="evidence-column">
        <header className="evidence-header">
          <h3>Evidencia Normativa Rankeada</h3>
          <p>
            {activeAssistantMsg
              ? `Mostrando ${activeAssistantMsg.chunks?.length ?? 0} fragmentos de la consulta seleccionada`
              : "Fragmentos recuperados de Supabase (Niveles 1–4)"}
          </p>
        </header>

        <div className="evidence-scroll">
          {!activeAssistantMsg ? (
            <p className="chunk-body">
              Realiza una consulta en el chat para inspeccionar en paralelo los fragmentos legales recuperados.
            </p>
          ) : !activeAssistantMsg.chunks || activeAssistantMsg.chunks.length === 0 ? (
            <div className="alert alert-warning">
              No se encontraron fragmentos citables en Supabase para esta consulta. Carga normas en la pestaña
              Documentos Normativos o ejecuta los scrapers oficiales.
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
              </article>
            ))
          )}
        </div>
      </aside>
    </div>
  );
}
