from decimal import Decimal
from typing import Literal, Optional
from pydantic import BaseModel
from tax_engine.canonical.schemas import CanonicalPurchaseRecord, CanonicalSalesRecord


class MatchDiscrepancy(BaseModel):
    doc_key_6: str
    doc_key_4: str
    group: Literal["en_erp_y_propuesta", "solo_en_propuesta", "solo_en_erp"]
    base_diff: Decimal = Decimal("0.00")
    igv_diff: Decimal = Decimal("0.00")
    exceeds_tolerance: bool = False
    reason: Optional[str] = None


class ThreeWayMatcher:
    def __init__(self, rounding_tolerance: Decimal = Decimal("1.00")) -> None:
        self.rounding_tolerance = rounding_tolerance

    def build_key_6(self, ruc: str, doc_type: str, series: str, number: str, issue_date: str, total: Decimal) -> str:
        return f"{ruc}|{doc_type}|{series}|{number}|{issue_date}|{total:.2f}"

    def build_key_4(self, ruc: str, doc_type: str, series: str, number: str) -> str:
        return f"{ruc}|{doc_type}|{series}|{number}"

    def match_purchases(
        self,
        erp_records: list[CanonicalPurchaseRecord],
        sire_records: list[CanonicalPurchaseRecord],
        xml_records: list[CanonicalPurchaseRecord],
    ) -> list[MatchDiscrepancy]:
        raise NotImplementedError

    def match_sales(
        self,
        erp_records: list[CanonicalSalesRecord],
        sire_records: list[CanonicalSalesRecord],
        xml_records: list[CanonicalSalesRecord],
    ) -> list[MatchDiscrepancy]:
        raise NotImplementedError
