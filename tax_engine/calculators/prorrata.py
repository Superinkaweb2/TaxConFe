from decimal import Decimal
from pydantic import BaseModel


class ProrrataMonthRow(BaseModel):
    period: str
    taxable_and_exports: Decimal = Decimal("0.00")
    non_taxable: Decimal = Decimal("0.00")
    total: Decimal = Decimal("0.00")


class ProrrataResult(BaseModel):
    months: list[ProrrataMonthRow]
    total_taxable_and_exports: Decimal
    total_non_taxable: Decimal
    total_12_months: Decimal
    coefficient_box_173: Decimal


class ProrrataCalculator:
    def compute(self, last_12_months: list[ProrrataMonthRow]) -> ProrrataResult:
        raise NotImplementedError
