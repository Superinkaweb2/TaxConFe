import os
from fastapi import APIRouter, HTTPException
import httpx
from backend.services.rag_service import (
    ConsultationRequest,
    ConsultationResponse,
    RagConsultationService,
)

router = APIRouter(prefix="/consultations", tags=["consultations"])


@router.post("/warmup")
async def warmup_consultation_worker() -> dict:
    if os.getenv("INFERENCE_BACKEND", "local").lower() == "modal":
        try:
            import modal

            app_name = os.getenv("MODAL_APP_NAME", "tax-con-fe")
            worker_cls = modal.Cls.from_name(app_name, "TaxInferenceWorker")
            worker_cls().ping.spawn()
            return {"status": "warming"}
        except Exception:
            return {"status": "skipped"}
    return {"status": "ready"}


@router.post("", response_model=ConsultationResponse)
async def create_consultation(payload: ConsultationRequest) -> ConsultationResponse:
    try:
        service = RagConsultationService()
        return service.answer_question(payload)
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"Supabase error: {exc.response.text}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
