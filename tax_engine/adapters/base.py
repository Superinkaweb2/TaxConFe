from abc import ABC, abstractmethod
from pathlib import Path
from tax_engine.canonical.schemas import (
    CanonicalLedgerEntry,
    CanonicalPurchaseRecord,
    CanonicalSalesRecord,
    CanonicalTaxCreditDoc,
    CanonicalTrialBalanceRow,
)


class BaseErpAdapter(ABC):
    erp_name: str

    @abstractmethod
    def parse_sales(self, file_path: Path, tenant_id: str, company_ruc: str, period: str) -> list[CanonicalSalesRecord]:
        raise NotImplementedError

    @abstractmethod
    def parse_purchases(self, file_path: Path, tenant_id: str, company_ruc: str, period: str) -> list[CanonicalPurchaseRecord]:
        raise NotImplementedError

    @abstractmethod
    def parse_ledger(self, file_path: Path, tenant_id: str, company_ruc: str, period: str) -> list[CanonicalLedgerEntry]:
        raise NotImplementedError

    @abstractmethod
    def parse_trial_balance(self, file_path: Path, tenant_id: str, company_ruc: str, period: str) -> list[CanonicalTrialBalanceRow]:
        raise NotImplementedError

    @abstractmethod
    def parse_tax_credits(self, file_path: Path, tenant_id: str, company_ruc: str, period: str) -> list[CanonicalTaxCreditDoc]:
        raise NotImplementedError
