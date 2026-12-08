from fastapi import APIRouter, HTTPException
import httpx
from backend.services.rag_service import (
    ConsultationRequest,
    ConsultationResponse,
    RagConsultationService,
)

router = APIRouter(prefix="/consultations", tags=["consultations"])


@router.post("", response_model=ConsultationResponse)
async def create_consultation(payload: ConsultationRequest) -> ConsultationResponse:
    try:
        service = RagConsultationService()
        return service.answer_question(payload)
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"Supabase error: {exc.response.text}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
