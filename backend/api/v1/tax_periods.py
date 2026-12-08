from fastapi import APIRouter, HTTPException
from backend.services.tax_orchestrator import PeriodExecutionRequest
from tax_engine.working_papers.schemas import WorkingPapersBundle

router = APIRouter(prefix="/tax-periods", tags=["tax-periods"])


@router.post("/run", response_model=WorkingPapersBundle)
async def run_tax_period(payload: PeriodExecutionRequest) -> WorkingPapersBundle:
    raise HTTPException(status_code=501, detail="Not implemented")
