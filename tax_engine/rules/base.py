from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel
from tax_engine.canonical.schemas import AlertSeverity, AlertTypology


class RuleDefinition(BaseModel):
    rule_id: str
    version: str
    typology: AlertTypology
    origin_case: str
    detection_check: str
    source: str
    threshold_criteria: str
    working_papers: list[str]
    effective_from: date
    effective_to: Optional[date] = None
    approved_by: str
    active: bool = True


class RuleFinding(BaseModel):
    rule_id: str
    rule_version: str
    typology: AlertTypology
    severity: AlertSeverity
    description: str
    amount_pen: Optional[Decimal] = None
    working_paper_ref: str
    counterparty_ruc: Optional[str] = None
    doc_key_4: Optional[str] = None


class BaseTaxRule(ABC):
    definition: RuleDefinition

    @abstractmethod
    def evaluate(self, context: dict) -> list[RuleFinding]:
        raise NotImplementedError
