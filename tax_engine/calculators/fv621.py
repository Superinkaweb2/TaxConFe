from decimal import Decimal
from pydantic import BaseModel
from tax_engine.canonical.schemas import DeclarationType


class Fv621Draft(BaseModel):
    company_ruc: str
    period: str
    declaration_type: DeclarationType = DeclarationType.ORIGINAL
    tax_regime: str = "RG"
    has_non_taxable_sales: bool = False
    box_100: Decimal = Decimal("0.00")
    box_101: Decimal = Decimal("0.00")
    box_102: Decimal = Decimal("0.00")
    box_103: Decimal = Decimal("0.00")
    box_105: Decimal = Decimal("0.00")
    box_106: Decimal = Decimal("0.00")
    box_109: Decimal = Decimal("0.00")
    box_112: Decimal = Decimal("0.00")
    box_127: Decimal = Decimal("0.00")
    box_131: Decimal = Decimal("0.00")
    box_107: Decimal = Decimal("0.00")
    box_108: Decimal = Decimal("0.00")
    box_110: Decimal = Decimal("0.00")
    box_111: Decimal = Decimal("0.00")
    box_113: Decimal = Decimal("0.00")
    box_114: Decimal = Decimal("0.00")
    box_115: Decimal = Decimal("0.00")
    box_116: Decimal = Decimal("0.00")
    box_117: Decimal = Decimal("0.00")
    box_119: Decimal = Decimal("0.00")
    box_120: Decimal = Decimal("0.00")
    box_122: Decimal = Decimal("0.00")
    box_169: Decimal = Decimal("0.00")
    box_172: Decimal = Decimal("0.00")
    box_173: Decimal = Decimal("0.0000")
    box_178: Decimal = Decimal("0.00")
    box_140: Decimal = Decimal("0.00")
    box_145: Decimal = Decimal("0.00")
    box_184: Decimal = Decimal("0.00")
    box_171: Decimal = Decimal("0.00")
    box_168: Decimal = Decimal("0.00")
    box_164: Decimal = Decimal("0.00")
    box_179: Decimal = Decimal("0.00")
    box_176: Decimal = Decimal("0.00")
    box_165: Decimal = Decimal("0.00")
    box_185: Decimal = Decimal("0.00")
    box_187: Decimal = Decimal("0.00")
    box_188: Decimal = Decimal("0.00")
    box_189: Decimal = Decimal("0.00")
    box_301: Decimal = Decimal("0.00")
    box_380: Decimal = Decimal("0.0000")
    box_315: Decimal = Decimal("0.0150")
    box_312: Decimal = Decimal("0.00")
    box_302: Decimal = Decimal("0.00")
    box_303: Decimal = Decimal("0.00")
    box_304: Decimal = Decimal("0.00")
    box_326: Decimal = Decimal("0.00")
    box_327: Decimal = Decimal("0.00")
    box_305: Decimal = Decimal("0.00")
    box_328: Decimal = Decimal("0.00")
    box_306: Decimal = Decimal("0.00")
    box_317: Decimal = Decimal("0.00")
    box_319: Decimal = Decimal("0.00")
    box_324: Decimal = Decimal("0.00")
    box_307: Decimal = Decimal("0.00")


class Fv621Calculator:
    def calculate(self, period_context: dict) -> Fv621Draft:
        raise NotImplementedError
