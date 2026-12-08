const API_BASE = "/api/v1";

const HIERARCHY_LABELS = {
  1: "Nivel 1 - Norma vigente",
  2: "Nivel 2 - Informe / Oficio SUNAT",
  3: "Nivel 3 - RTF Observancia Obligatoria",
  4: "Nivel 4 - Otras RTF / Casaciones",
  5: "Nivel 5 - Señal especialista (no citable)"
};

function escapeHtml(text) {
  return String(text ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function showAlert(containerId, kind, message) {
  const el = document.getElementById(containerId);
  if (!el) return;
  if (!message) {
    el.innerHTML = "";
    return;
  }
  el.innerHTML = `<div class="alert alert-${kind}">${escapeHtml(message)}</div>`;
}

async function parseError(response) {
  try {
    const data = await response.json();
    if (typeof data?.detail === "string") return data.detail;
  } catch {
  }
  return `Error HTTP ${response.status}`;
}

function switchTab(tabName) {
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tabName);
  });
  ["documents", "consultations", "curation"].forEach((name) => {
    const section = document.getElementById(`tab-${name}`);
    if (section) section.style.display = name === tabName ? "block" : "none";
  });
  if (tabName === "documents") void loadDocuments();
  if (tabName === "curation") void loadPendingCurations();
}

async function loadDocuments() {
  const listEl = document.getElementById("doc-list");
  const countEl = document.getElementById("doc-count");
  try {
    const res = await fetch(`${API_BASE}/documents`);
    if (!res.ok) throw new Error(await parseError(res));
    const docs = await res.json();
    countEl.textContent = String(docs.length);
    if (docs.length === 0) {
      listEl.innerHTML = `<p class="subtitle">Aún no hay documentos normativos cargados en Supabase.</p>`;
      return;
    }
    const rows = docs.map((doc) => `
      <tr>
        <td><strong>${escapeHtml(doc.norm_number)}</strong></td>
        <td>${escapeHtml(doc.title)}</td>
        <td><span class="badge ${doc.hierarchy_level === 5 ? "badge-warn" : ""}">${escapeHtml(HIERARCHY_LABELS[doc.hierarchy_level] || `Nivel ${doc.hierarchy_level}`)}</span></td>
        <td>${escapeHtml(doc.source_name)}</td>
        <td>${escapeHtml(doc.effective_from || "-")}</td>
      </tr>
    `).join("");
    listEl.innerHTML = `
      <table class="table">
        <thead>
          <tr><th>Norma</th><th>Título</th><th>Jerarquía</th><th>Fuente</th><th>Vigencia</th></tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    `;
  } catch (err) {
    showAlert("doc-alert", "error", err.message);
  }
}

async function handleDocUpload(event) {
  event.preventDefault();
  const form = event.target;
  const submitBtn = document.getElementById("doc-submit");
  showAlert("doc-alert", "", "");
  submitBtn.disabled = true;
  submitBtn.textContent = "Procesando e indexando...";
  try {
    const formData = new FormData(form);
    if (!formData.get("effective_from")) formData.delete("effective_from");
    if (!formData.get("source_url")) formData.delete("source_url");
    const res = await fetch(`${API_BASE}/documents/upload`, { method: "POST", body: formData });
    if (!res.ok) throw new Error(await parseError(res));
    const data = await res.json();
    showAlert("doc-alert", "success", `Documento ${data.norm_number} indexado en Supabase con ${data.chunks_indexed} fragmentos.`);
    form.reset();
    await loadDocuments();
  } catch (err) {
    showAlert("doc-alert", "error", err.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Subir e indexar en Supabase";
  }
}

async function handleConsultation(event) {
  event.preventDefault();
  const question = document.getElementById("tax-question").value.trim();
  const topK = Number(document.getElementById("tax-topk").value);
  const submitBtn = document.getElementById("consult-submit");
  const answerEl = document.getElementById("consult-answer");
  const chunksEl = document.getElementById("consult-chunks");
  if (!question) return;
  showAlert("consult-alert", "", "");
  submitBtn.disabled = true;
  submitBtn.textContent = "Generando respuesta...";
  try {
    const res = await fetch(`${API_BASE}/consultations`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, top_k: topK })
    });
    if (!res.ok) throw new Error(await parseError(res));
    const data = await res.json();
    answerEl.innerHTML = `
      <div style="margin-top: 20px;">
        <div class="chunk-meta">
          <span class="badge">Adaptador: ${escapeHtml(data.adapter_version)}</span>
          <span class="badge">ID curaduría: ${escapeHtml(data.consultation_id.slice(0, 8))}</span>
          ${data.insufficient_evidence ? `<span class="badge badge-warn">Evidencia insuficiente</span>` : ""}
        </div>
        <div class="answer-box">${escapeHtml(data.answer)}</div>
        <p class="subtitle" style="margin-top: 10px;">Guardado automáticamente en el Panel de Curaduría HITL.</p>
      </div>
    `;
    if (!data.retrieved_chunks || data.retrieved_chunks.length === 0) {
      chunksEl.innerHTML = `<div class="alert alert-warning">No se encontraron fragmentos citables en Supabase. Sube documentos primero.</div>`;
    } else {
      chunksEl.innerHTML = data.retrieved_chunks.map((c) => `
        <div class="chunk-box">
          <div class="chunk-meta">
            <span class="badge">Nivel ${escapeHtml(c.hierarchy_level)}</span>
            <strong>${escapeHtml(c.norm_number)}</strong>
            ${c.article_ref ? `<span>(${escapeHtml(c.article_ref)})</span>` : ""}
            <span style="color: #5b6b82;">${escapeHtml(c.source_name)}</span>
          </div>
          <div style="font-size: 13px;">${escapeHtml(c.content)}</div>
        </div>
      `).join("");
    }
  } catch (err) {
    showAlert("consult-alert", "error", err.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Consultar IA Propia";
  }
}

async function submitCuration(recordId, action) {
  showAlert("curation-alert", "", "");
  const reviewerId = document.getElementById("reviewer-id").value.trim() || "contador_revisor_1";
  const editedText = document.getElementById(`edit-${recordId}`)?.value || "";
  const basisRaw = document.getElementById(`basis-${recordId}`)?.value || "";
  const verifiedLegalBasis = basisRaw.split(",").map((x) => x.trim()).filter(Boolean);
  try {
    const res = await fetch(`${API_BASE}/curation/feedback`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        consultation_id: recordId,
        action,
        curated_response: action === "edit" ? editedText : undefined,
        verified_legal_basis: verifiedLegalBasis,
        reviewer_user_id: reviewerId
      })
    });
    if (!res.ok) throw new Error(await parseError(res));
    showAlert("curation-alert", "success", `Registro ${recordId.slice(0, 8)} actualizado (${action}).`);
    await loadPendingCurations();
  } catch (err) {
    showAlert("curation-alert", "error", err.message);
  }
}

async function loadPendingCurations() {
  const listEl = document.getElementById("curation-list");
  try {
    const res = await fetch(`${API_BASE}/curation/pending`);
    if (!res.ok) throw new Error(await parseError(res));
    const records = await res.json();
    if (records.length === 0) {
      listEl.innerHTML = `<div class="card"><p class="subtitle">No hay consultas pendientes de curaduría.</p></div>`;
      return;
    }
    listEl.innerHTML = records.map((rec) => `
      <div class="card">
        <div class="chunk-meta">
          <span class="badge">Pendiente</span>
          <strong>ID: ${escapeHtml(rec.record_id.slice(0, 8))}</strong>
        </div>
        <p><strong>Consulta:</strong> ${escapeHtml(rec.question)}</p>
        <div class="field" style="margin-bottom: 12px;">
          <label for="edit-${escapeHtml(rec.record_id)}">Respuesta del modelo (editable)</label>
          <textarea id="edit-${escapeHtml(rec.record_id)}" rows="4">${escapeHtml(rec.curated_response || rec.model_response)}</textarea>
        </div>
        <div class="field" style="margin-bottom: 12px;">
          <label for="basis-${escapeHtml(rec.record_id)}">Base legal verificada (separada por comas)</label>
          <input id="basis-${escapeHtml(rec.record_id)}" type="text" placeholder="Ej. D.S. 055-99-EF Art. 17, Ley 29666" />
        </div>
        <div class="actions-row">
          <button type="button" class="btn btn-success" data-action="approve" data-id="${escapeHtml(rec.record_id)}">Aprobar respuesta</button>
          <button type="button" class="btn btn-primary" data-action="edit" data-id="${escapeHtml(rec.record_id)}">Guardar corrección</button>
          <button type="button" class="btn btn-danger" data-action="reject" data-id="${escapeHtml(rec.record_id)}">Rechazar</button>
        </div>
      </div>
    `).join("");

    listEl.querySelectorAll("button[data-action]").forEach((btn) => {
      btn.addEventListener("click", () => {
        void submitCuration(btn.dataset.id, btn.dataset.action);
      });
    });
  } catch (err) {
    showAlert("curation-alert", "error", err.message);
  }
}

async function handleExportDataset() {
  showAlert("curation-alert", "", "");
  const batchVersion = document.getElementById("batch-version").value.trim() || "v0.2";
  try {
    const res = await fetch(`${API_BASE}/curation/export/${encodeURIComponent(batchVersion)}`, { method: "POST" });
    if (!res.ok) throw new Error(await parseError(res));
    const data = await res.json();
    showAlert("curation-alert", "success", `Dataset exportado listo para QLoRA: ${data.dataset_path}`);
  } catch (err) {
    showAlert("curation-alert", "error", err.message);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });
  document.getElementById("doc-form").addEventListener("submit", handleDocUpload);
  document.getElementById("consult-form").addEventListener("submit", handleConsultation);
  document.getElementById("curation-refresh").addEventListener("click", () => void loadPendingCurations());
  document.getElementById("curation-export").addEventListener("click", () => void handleExportDataset());
  void loadDocuments();
});
