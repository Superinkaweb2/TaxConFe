import type {
  ConsultationRequestDto,
  ConsultationResponseDto,
  CurationRecordDto,
  CurationSubmissionDto,
  DocumentListItemDto,
  DocumentUploadResponseDto,
  ExportDatasetResponseDto,
  OfficialSyncReportDto
} from "../types/api";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

async function parseError(response: Response): Promise<string> {
  try {
    const data = await response.json();
    if (typeof data?.detail === "string") {
      return data.detail;
    }
  } catch {
  }
  return `Error HTTP ${response.status}`;
}

export async function fetchNormativeDocuments(): Promise<DocumentListItemDto[]> {
  const response = await fetch(`${API_BASE_URL}/documents`);
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function uploadNormativeDocument(formData: FormData): Promise<DocumentUploadResponseDto> {
  const response = await fetch(`${API_BASE_URL}/documents/upload`, {
    method: "POST",
    body: formData
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function importNormativeUrl(url: string): Promise<DocumentUploadResponseDto> {
  const response = await fetch(`${API_BASE_URL}/documents/import-url`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url })
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function syncOfficialSources(
  sources?: string[],
  maxPerSource = 4
): Promise<OfficialSyncReportDto> {
  const response = await fetch(`${API_BASE_URL}/documents/sync-official`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      sources: sources ?? [
        "sunat",
        "el_peruano",
        "congreso",
        "gob_pe_congreso",
        "tribunal_fiscal_gob",
        "tribunal_fiscal_mef",
        "sbs"
      ],
      max_per_source: maxPerSource
    })
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function warmupConsultationEngine(): Promise<void> {
  try {
    await fetch(`${API_BASE_URL}/consultations/warmup`, { method: "POST" });
  } catch {
  }
}

export async function askTaxConsultation(payload: ConsultationRequestDto): Promise<ConsultationResponseDto> {
  let lastError: Error | null = null;
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const response = await fetch(`${API_BASE_URL}/consultations`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      if (response.ok) {
        return response.json();
      }
      const msg = await parseError(response);
      if (attempt < 2 && response.status >= 500) {
        lastError = new Error(msg);
        await new Promise((resolve) => window.setTimeout(resolve, 4000));
        continue;
      }
      throw new Error(msg);
    } catch (err) {
      lastError = err instanceof Error ? err : new Error("Error de conexión con el asistente.");
      if (attempt < 2) {
        await new Promise((resolve) => window.setTimeout(resolve, 4000));
        continue;
      }
    }
  }
  throw lastError ?? new Error("No se pudo completar la consulta en este momento.");
}

export async function fetchPendingCurations(): Promise<CurationRecordDto[]> {
  const response = await fetch(`${API_BASE_URL}/curation/pending`);
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function fetchSupervisorQueue(): Promise<CurationRecordDto[]> {
  const response = await fetch(`${API_BASE_URL}/curation/supervisor-queue`);
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function submitCurationFeedback(payload: CurationSubmissionDto): Promise<CurationRecordDto> {
  const response = await fetch(`${API_BASE_URL}/curation/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function exportTrainingDataset(batchVersion: string): Promise<ExportDatasetResponseDto> {
  const response = await fetch(`${API_BASE_URL}/curation/export/${encodeURIComponent(batchVersion)}`, {
    method: "POST"
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function fetchUserRole(
  email: string
): Promise<{ email: string; role: "superadmin" | "supervisor" | "ingesta" | "contador" }> {
  const response = await fetch(`${API_BASE_URL}/users/role?email=${encodeURIComponent(email)}`);
  if (!response.ok) {
    return { email, role: "contador" };
  }
  return response.json();
}
