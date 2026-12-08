from pydantic import BaseModel
from tax_engine.canonical.schemas import CanonicalPurchaseRecord


class DuplicateAlert(BaseModel):
    doc_key_4: str
    current_period: str
    prior_declared_period: str


class DuplicateDetector:
    def __init__(self, lookback_months: int = 2) -> None:
        self.lookback_months = lookback_months

    def detect(
        self,
        current_records: list[CanonicalPurchaseRecord],
        prior_declared_records: list[CanonicalPurchaseRecord],
    ) -> list[DuplicateAlert]:
        raise NotImplementedError
