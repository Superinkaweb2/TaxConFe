from tax_engine.calculators.fv617 import Fv617Draft
from tax_engine.calculators.fv621 import Fv621Draft


def test_fv621_and_fv617_draft_contracts() -> None:
    draft_621 = Fv621Draft(company_ruc="20100000001", period="2026-09")
    draft_617 = Fv617Draft(company_ruc="20100000001", period="2026-09")
    assert draft_621.period == draft_617.period
