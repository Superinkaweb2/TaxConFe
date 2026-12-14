from fastapi import APIRouter, HTTPException
import httpx
from backend.services.curation_service import (
    CurationRecordResponse,
    CurationService,
    CurationSubmission,
)

router = APIRouter(prefix="/curation", tags=["curation"])


@router.get("/pending", response_model=list[CurationRecordResponse])
async def list_pending_curations() -> list[CurationRecordResponse]:
    try:
        return CurationService().list_pending()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"Supabase error: {exc.response.text}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/supervisor-queue", response_model=list[CurationRecordResponse])
async def list_supervisor_queue() -> list[CurationRecordResponse]:
    try:
        return CurationService().list_pending_supervisor()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"Supabase error: {exc.response.text}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/feedback", response_model=CurationRecordResponse)
async def submit_curation_feedback(payload: CurationSubmission) -> CurationRecordResponse:
    try:
        return CurationService().submit_feedback(payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"Supabase error: {exc.response.text}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/export/{batch_version}")
async def export_training_dataset(batch_version: str) -> dict[str, str]:
    try:
        output_path = CurationService().export_approved_jsonl(batch_version)
        return {"batch_version": batch_version, "dataset_path": output_path}
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"Supabase error: {exc.response.text}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
