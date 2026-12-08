from decimal import Decimal
from tax_engine.matching.three_way_matcher import ThreeWayMatcher
from tax_engine.rules.catalog import INITIAL_RULE_CATALOG


def test_initial_rule_catalog_contains_r01_to_r14() -> None:
    rule_ids = [rule.rule_id for rule in INITIAL_RULE_CATALOG]
    assert len(rule_ids) == 14
    assert rule_ids[0] == "R-01"
    assert rule_ids[-1] == "R-14"


def test_matcher_keys_shape() -> None:
    matcher = ThreeWayMatcher()
    key_4 = matcher.build_key_4("20100000001", "01", "F001", "0000123")
    key_6 = matcher.build_key_6("20100000001", "01", "F001", "0000123", "2026-09-15", Decimal("1180"))
    assert key_4 == "20100000001|01|F001|0000123"
    assert key_6 == "20100000001|01|F001|0000123|2026-09-15|1180.00"
