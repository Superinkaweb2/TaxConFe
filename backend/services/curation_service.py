from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Literal, Optional
from pydantic import BaseModel, Field
from backend.core.config import get_settings
from backend.db.supabase_client import SupabaseRestClient


class CurationSubmission(BaseModel):
    consultation_id: str
    action: Literal["approve", "edit", "reject"]
    curated_response: Optional[str] = None
    verified_legal_basis: list[str] = Field(default_factory=list)
    reviewer_user_id: str
    reviewer_role: Literal["superadmin", "supervisor", "ingesta", "contador"] = "ingesta"


class CurationRecordResponse(BaseModel):
    record_id: str
    status: str
    question: str
    model_response: str
    curated_response: Optional[str] = None
    verified_legal_basis: list[str] = Field(default_factory=list)
    reviewer_user_id: Optional[str] = None


class CurationService:
    def __init__(self, supabase_client: Optional[SupabaseRestClient] = None) -> None:
        self._client = supabase_client

    def _get_client(self) -> SupabaseRestClient:
        if self._client is None:
            self._client = SupabaseRestClient()
        return self._client

    def _to_response(self, row: dict) -> CurationRecordResponse:
        return CurationRecordResponse(
            record_id=row["id"],
            status=row["status"],
            question=row["question"],
            model_response=row["model_response"],
            curated_response=row.get("curated_response"),
            verified_legal_basis=list(row.get("verified_legal_basis") or []),
            reviewer_user_id=row.get("reviewer_user_id"),
        )

    def submit_feedback(self, submission: CurationSubmission) -> CurationRecordResponse:
        client = self._get_client()
        existing = client.select(
            "dataset_entrenamiento",
            params={"select": "*", "id": f"eq.{submission.consultation_id}"},
        )
        if not existing:
            raise ValueError(f"Consultation record not found: {submission.consultation_id}")

        row = existing[0]
        if submission.action == "reject":
            target_status = "rejected"
        elif submission.reviewer_role in ("supervisor", "superadmin"):
            target_status = "approved"
        else:
            target_status = "pending_supervisor"

        base_answer = row.get("curated_response") or row["model_response"]
        curated_text = (
            submission.curated_response.strip()
            if submission.action == "edit" and submission.curated_response and submission.curated_response.strip()
            else base_answer
        )
        updated_rows = client.update(
            "dataset_entrenamiento",
            match_params={"id": f"eq.{submission.consultation_id}"},
            payload={
                "status": target_status,
                "curated_response": curated_text,
                "verified_legal_basis": submission.verified_legal_basis,
                "reviewer_user_id": submission.reviewer_user_id,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        return self._to_response(updated_rows[0])

    def list_pending(self) -> list[CurationRecordResponse]:
        client = self._get_client()
        rows = client.select(
            "dataset_entrenamiento",
            params={"select": "*", "status": "eq.pending", "order": "created_at.desc", "limit": "50"},
        )
        return [self._to_response(row) for row in rows]

    def list_pending_supervisor(self) -> list[CurationRecordResponse]:
        client = self._get_client()
        rows = client.select(
            "dataset_entrenamiento",
            params={"select": "*", "status": "eq.pending_supervisor", "order": "updated_at.desc", "limit": "50"},
        )
        return [self._to_response(row) for row in rows]

    def export_approved_jsonl(self, batch_version: str) -> str:
        client = self._get_client()
        approved_rows = client.select(
            "dataset_entrenamiento",
            params={"select": "*", "status": "eq.approved", "order": "created_at.asc"},
        )
        settings = get_settings()
        output_dir = Path(settings.data_datasets_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"train_{batch_version}.jsonl"

        lines: list[str] = []
        for row in approved_rows:
            legal_refs = row.get("verified_legal_basis") or []
            context_text = " | ".join(legal_refs) if legal_refs else "Normativa tributaria verificada por supervisor."
            sample = {
                "instruction": row["question"],
                "context": context_text,
                "response": row.get("curated_response") or row["model_response"],
                "legal_citations": legal_refs,
                "source_origin": "supervisor_approved",
            }
            lines.append(json.dumps(sample, ensure_ascii=False))
            client.update(
                "dataset_entrenamiento",
                match_params={"id": f"eq.{row['id']}"},
                payload={"exported_batch_version": batch_version},
            )

        output_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        return str(output_path)
