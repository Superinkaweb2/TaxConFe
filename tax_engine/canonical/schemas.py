from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Literal, Optional
from pydantic import BaseModel


class CurrencyCode(str, Enum):
    PEN = "PEN"
    USD = "USD"
    EUR = "EUR"


class DeclarationType(str, Enum):
    ORIGINAL = "original"
    SUSTITUTORIA = "sustitutoria"
    RECTIFICATORIA = "rectificatoria"


class PurchaseDestination(str, Enum):
    GRAVADO = "gravado"
    MIXTO = "mixto"
    NO_GRAVADO = "no_gravado"
    SIN_CREDITO = "sin_credito"


class SalesClassification(str, Enum):
    GRAVADA = "gravada"
    EXPORTACION = "exportacion"
    EXONERADA = "exonerada"
    INAFECTA = "inafecta"
    OTRAS_VENTAS = "otras_ventas"


class AlertSeverity(str, Enum):
    ROJO = "rojo"
    AMBAR = "ambar"
    VERDE = "verde"


class AlertTypology(str, Enum):
    VALOR = "valor"
    CONCEPTO = "concepto"
    CAUSALIDAD = "causalidad"
    FEHACIENCIA = "fehaciencia"
    DEVENGO = "devengo"
    CONTRAPARTE_RIESGO = "contraparte_riesgo"
    FORMAL = "formal"


class CanonicalSalesRecord(BaseModel):
    tenant_id: str
    company_ruc: str
    period: str
    source_layer: Literal["erp", "sire_rvie", "xml_cdr", "operational"]
    customer_doc_type: str
    customer_doc_number: str
    customer_name: str
    doc_type: str
    series: str
    number: str
    issue_date: date
    currency: CurrencyCode = CurrencyCode.PEN
    exchange_rate: Decimal = Decimal("1.000")
    taxable_base: Decimal = Decimal("0.00")
    igv_amount: Decimal = Decimal("0.00")
    non_taxable_base: Decimal = Decimal("0.00")
    export_amount: Decimal = Decimal("0.00")
    total_amount: Decimal = Decimal("0.00")
    classification: SalesClassification = SalesClassification.GRAVADA
    accounting_account: Optional[str] = None
    cost_center: Optional[str] = None
    description: Optional[str] = None
    referenced_doc_type: Optional[str] = None
    referenced_series: Optional[str] = None
    referenced_number: Optional[str] = None
    dam_number: Optional[str] = None
    is_voided: bool = False


class CanonicalPurchaseRecord(BaseModel):
    tenant_id: str
    company_ruc: str
    period: str
    source_layer: Literal["erp", "sire_rce", "xml_cdr"]
    supplier_ruc: str
    supplier_name: str
    supplier_country: str = "PE"
    doc_type: str
    series: str
    number: str
    issue_date: date
    annotation_period: str
    currency: CurrencyCode = CurrencyCode.PEN
    exchange_rate: Decimal = Decimal("1.000")
    taxable_base: Decimal = Decimal("0.00")
    igv_amount: Decimal = Decimal("0.00")
    non_taxable_base: Decimal = Decimal("0.00")
    total_amount: Decimal = Decimal("0.00")
    destination: PurchaseDestination = PurchaseDestination.GRAVADO
    accounting_account: Optional[str] = None
    cost_center: Optional[str] = None
    description: Optional[str] = None
    detraction_constancy: Optional[str] = None
    detraction_date: Optional[date] = None
    supplier_ruc_status: Optional[str] = None
    supplier_ruc_condition: Optional[str] = None
    is_ssco: bool = False
    is_non_domiciled: bool = False
    is_import_dam: bool = False
    is_purchase_liquidation: bool = False
    referenced_doc_type: Optional[str] = None
    referenced_series: Optional[str] = None
    referenced_number: Optional[str] = None


class CanonicalLedgerEntry(BaseModel):
    tenant_id: str
    company_ruc: str
    period: str
    account_code: str
    entry_date: date
    voucher_number: str
    debit: Decimal = Decimal("0.00")
    credit: Decimal = Decimal("0.00")
    currency: CurrencyCode = CurrencyCode.PEN
    description: Optional[str] = None
    related_ruc: Optional[str] = None
    related_doc_key: Optional[str] = None


class CanonicalTrialBalanceRow(BaseModel):
    tenant_id: str
    company_ruc: str
    period: str
    account_code: str
    account_name: str
    opening_debit: Decimal = Decimal("0.00")
    opening_credit: Decimal = Decimal("0.00")
    period_debit: Decimal = Decimal("0.00")
    period_credit: Decimal = Decimal("0.00")
    closing_debit: Decimal = Decimal("0.00")
    closing_credit: Decimal = Decimal("0.00")


class CanonicalBankMovement(BaseModel):
    tenant_id: str
    company_ruc: str
    period: str
    bank_name: str
    account_number: str
    is_detraction_account: bool = False
    operation_date: date
    operation_number: str
    description: str
    amount: Decimal
    currency: CurrencyCode = CurrencyCode.PEN
    linked_ruc: Optional[str] = None
    linked_doc_key: Optional[str] = None


class CanonicalTaxCreditDoc(BaseModel):
    tenant_id: str
    company_ruc: str
    period: str
    credit_type: Literal["percepcion_igv", "retencion_igv", "detraccion", "retencion_renta", "pago_previo", "itan"]
    counterparty_ruc: str
    counterparty_name: str
    document_number: str
    issue_date: date
    client_amount: Decimal = Decimal("0.00")
    sol_amount: Decimal = Decimal("0.00")
    tribute_code: Optional[str] = None


class SireInconsistencyRecord(BaseModel):
    tenant_id: str
    company_ruc: str
    period: str
    register_type: Literal["rce", "rvie"]
    code: str
    severity: AlertSeverity
    message: str
    doc_key_4: str
    doc_key_6: str
