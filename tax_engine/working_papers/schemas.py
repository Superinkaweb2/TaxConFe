from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field
from tax_engine.calculators.fv617 import Fv617Draft
from tax_engine.calculators.fv621 import Fv621Draft
from tax_engine.calculators.prorrata import ProrrataResult
from tax_engine.canonical.schemas import AlertSeverity, AlertTypology


class Pt01IntegrityRow(BaseModel):
    concept: str
    register_or_pt_amount: Decimal = Decimal("0.00")
    ledger_or_balance_amount: Decimal = Decimal("0.00")
    difference: Decimal = Decimal("0.00")
    explanation: Optional[str] = None


class Pt01ErpIntegrity(BaseModel):
    company_ruc: str
    period: str
    rows: list[Pt01IntegrityRow] = Field(default_factory=list)
    balanced: bool = False


class Pt07PendingItem(BaseModel):
    item_number: int
    created_date: date
    topic: str
    required_information: str
    owner: str
    phase: str
    status: str = "abierto"
    resolved_date: Optional[date] = None
    comment: Optional[str] = None


class Pt08ChecklistItem(BaseModel):
    phase: int
    control_name: str
    completed: bool = False
    pt_reference: str
    comment: Optional[str] = None


class Pt08ClosingChecklist(BaseModel):
    company_ruc: str
    period: str
    prepared_by: Optional[str] = None
    reviewed_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    has_open_red_alerts: bool = False
    items: list[Pt08ChecklistItem] = Field(default_factory=list)


class Pt11AlertLogEntry(BaseModel):
    alert_number: int
    company_ruc: str
    period: str
    typology: AlertTypology
    severity: AlertSeverity
    description: str
    amount_pen: Optional[Decimal] = None
    support_ref: str
    counterparty_ruc: Optional[str] = None
    public_source_checked: Optional[str] = None
    checked_date: Optional[date] = None
    check_result: Optional[str] = None
    client_alert_text: Optional[str] = None
    status: str = "abierta"
    derived_rule_id: Optional[str] = None


class Pt12PublicQueryRecord(BaseModel):
    source_name: str
    entity: str
    purpose: str
    frequency: str
    pt_reference: str
    last_queried_period: Optional[str] = None
    comment: Optional[str] = None


class WorkingPapersBundle(BaseModel):
    tenant_id: str
    company_ruc: str
    period: str
    pt01: Pt01ErpIntegrity
    pt02_rows: list[dict] = Field(default_factory=list)
    pt03_rows: list[dict] = Field(default_factory=list)
    pt04_rows: list[dict] = Field(default_factory=list)
    pt05_fv621: Fv621Draft
    pt05b_prorrata: Optional[ProrrataResult] = None
    pt06_fv617: Fv617Draft
    pt07_pendings: list[Pt07PendingItem] = Field(default_factory=list)
    pt08_closing: Pt08ClosingChecklist
    pt09_rows: list[dict] = Field(default_factory=list)
    pt10_rows: list[dict] = Field(default_factory=list)
    pt11_alerts: list[Pt11AlertLogEntry] = Field(default_factory=list)
    pt12_queries: list[Pt12PublicQueryRecord] = Field(default_factory=list)
