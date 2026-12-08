from datetime import date
from decimal import Decimal
from typing import Literal, Optional
from pydantic import BaseModel, Field
from tax_engine.canonical.schemas import DeclarationType


class NonDomiciledWithholdingItem(BaseModel):
    supplier_name: str
    country_code: str
    invoice_number: str
    invoice_date: date
    income_type: Literal[
        "intereses",
        "alquiler_naves_aeronaves",
        "regalias",
        "dividendos",
        "asistencia_tecnica",
        "espectaculos",
        "valores_mobiliarios",
        "servicios_digitales",
        "otros_servicios",
    ]
    treaty_regime: Literal["cdi", "can_decision_578", "art_56_lir"]
    has_valid_residence_certificate: bool = False
    certificate_valid_until: Optional[date] = None
    most_favored_nation_applied: bool = False
    base_pen: Decimal = Decimal("0.00")
    withholding_rate: Decimal = Decimal("0.30")
    withholding_amount_pen: Decimal = Decimal("0.00")
    igv_1041_amount_pen: Decimal = Decimal("0.00")
    fv1662_payment_constancy: Optional[str] = None
    linked_fv621_credit_period: Optional[str] = None


class PurchaseLiquidationItem(BaseModel):
    series_number: str
    base_pen: Decimal = Decimal("0.00")
    igv_withheld_pen: Decimal = Decimal("0.00")
    income_tax_withheld_pen: Decimal = Decimal("0.00")


class Fv617Draft(BaseModel):
    company_ruc: str
    period: str
    declaration_type: DeclarationType = DeclarationType.ORIGINAL
    non_domiciled_items: list[NonDomiciledWithholdingItem] = Field(default_factory=list)
    purchase_liquidations: list[PurchaseLiquidationItem] = Field(default_factory=list)
    second_category_base_pen: Decimal = Decimal("0.00")
    second_category_withholding_pen: Decimal = Decimal("0.00")
    total_non_domiciled_withholding_pen: Decimal = Decimal("0.00")
    total_igv_1041_credit_for_fv621: Decimal = Decimal("0.00")
    prior_payments_pen: Decimal = Decimal("0.00")
    moratory_interest_pen: Decimal = Decimal("0.00")
    amount_to_pay_pen: Decimal = Decimal("0.00")


class Fv617Calculator:
    def calculate(self, period_context: dict) -> Fv617Draft:
        raise NotImplementedError
