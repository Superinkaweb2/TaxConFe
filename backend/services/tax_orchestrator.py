from pydantic import BaseModel
from tax_engine.working_papers.schemas import WorkingPapersBundle


class PeriodExecutionRequest(BaseModel):
    tenant_id: str
    company_ruc: str
    period: str
    erp_name: str = "contanet"


class TaxPeriodOrchestrator:
    def run_monthly_pipeline(self, request: PeriodExecutionRequest) -> WorkingPapersBundle:
        raise NotImplementedError
