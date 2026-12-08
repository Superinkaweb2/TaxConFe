from decimal import Decimal
from pydantic import BaseModel
from tax_engine.canonical.schemas import CanonicalPurchaseRecord, CanonicalSalesRecord


class GroupMatrixEntry(BaseModel):
    issuer_ruc: str
    receiver_ruc: str
    doc_key_4: str
    days_diff: int = 0
    base_diff: Decimal = Decimal("0.00")
    igv_diff: Decimal = Decimal("0.00")
    detraction_verified: bool = False
    status: str = "pendiente"


class GroupMatrixMatcher:
    def reconcile_group(
        self,
        group_sales: list[CanonicalSalesRecord],
        group_purchases: list[CanonicalPurchaseRecord],
    ) -> list[GroupMatrixEntry]:
        raise NotImplementedError
