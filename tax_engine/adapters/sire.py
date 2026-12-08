from pathlib import Path
from tax_engine.canonical.schemas import (
    CanonicalPurchaseRecord,
    CanonicalSalesRecord,
    SireInconsistencyRecord,
)


class SireAdapter:
    def parse_rce_proposal(self, file_path: Path, tenant_id: str, company_ruc: str, period: str) -> list[CanonicalPurchaseRecord]:
        raise NotImplementedError

    def parse_rvie_proposal(self, file_path: Path, tenant_id: str, company_ruc: str, period: str) -> list[CanonicalSalesRecord]:
        raise NotImplementedError

    def parse_inconsistencies(self, file_path: Path, tenant_id: str, company_ruc: str, period: str) -> list[SireInconsistencyRecord]:
        raise NotImplementedError
