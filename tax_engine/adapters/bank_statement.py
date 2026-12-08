from pathlib import Path
from tax_engine.canonical.schemas import CanonicalBankMovement


class BankStatementAdapter:
    def parse_statement(
        self,
        file_path: Path,
        tenant_id: str,
        company_ruc: str,
        period: str,
        is_detraction_account: bool = False,
    ) -> list[CanonicalBankMovement]:
        raise NotImplementedError
