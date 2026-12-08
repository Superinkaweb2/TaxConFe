from pathlib import Path
from tax_engine.adapters.base import BaseErpAdapter
from tax_engine.canonical.schemas import (
    CanonicalLedgerEntry,
    CanonicalPurchaseRecord,
    CanonicalSalesRecord,
    CanonicalTaxCreditDoc,
    CanonicalTrialBalanceRow,
)


class ContanetAdapter(BaseErpAdapter):
    erp_name = "contanet"

    def parse_sales(self, file_path: Path, tenant_id: str, company_ruc: str, period: str) -> list[CanonicalSalesRecord]:
        raise NotImplementedError

    def parse_purchases(self, file_path: Path, tenant_id: str, company_ruc: str, period: str) -> list[CanonicalPurchaseRecord]:
        raise NotImplementedError

    def parse_ledger(self, file_path: Path, tenant_id: str, company_ruc: str, period: str) -> list[CanonicalLedgerEntry]:
        raise NotImplementedError

    def parse_trial_balance(self, file_path: Path, tenant_id: str, company_ruc: str, period: str) -> list[CanonicalTrialBalanceRow]:
        raise NotImplementedError

    def parse_tax_credits(self, file_path: Path, tenant_id: str, company_ruc: str, period: str) -> list[CanonicalTaxCreditDoc]:
        raise NotImplementedError
