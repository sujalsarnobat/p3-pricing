import json
from pathlib import Path

import pytest

from app.engine.compile import compile_rules
from app.engine.model import Facts, build_cart
from app.engine.price import price
from app.engine.trace import canonical_json
from harness.oracle import oracle_total
from tests.helpers import check_invariants

CARTS = json.loads((Path(__file__).parent / "carts.json").read_text())
VERSION = 12


def run(c):
    rs = compile_rules(c["rules"], VERSION)
    cart = build_cart(c["cart"])
    facts = Facts.from_dict(c["facts"])
    res = price(cart, rs, facts, c.get("max_nodes", 20000))
    return rs, cart, facts, res


def test_pack_shape():
    assert len(CARTS) == 40
    assert len({c["id"] for c in CARTS}) == 40
    assert sum(1 for c in CARTS if "greedy_total" in c) == 8


@pytest.mark.parametrize("c", CARTS, ids=[c["id"] for c in CARTS])
def test_golden(c):
    rs, cart, facts, res = run(c)
    check_invariants(res)
    assert res["trace"]["version"] == VERSION
    assert res["total"] == c["expected_total"]
    assert sorted(e["rule"] for e in res["trace"]["applied"]) == c["expected_applied_rules"]
    if "expected_rejected" in c:
        assert {e["rule"]: e["reason"] for e in res["trace"]["rejected"]} == c["expected_rejected"]
    if "greedy_total" in c:
        assert c["expected_total"] < c["greedy_total"]
    if "expected_line_order_discounts" in c:
        assert [l["order_discount"] for l in res["lines"]] == c["expected_line_order_discounts"]
    if "expected_line_item_discounts" in c:
        assert [l["item_discount"] for l in res["lines"]] == c["expected_line_item_discounts"]
    for rule, uids in c.get("expected_trace_units", {}).items():
        assert next(e["units"] for e in res["trace"]["applied"] if e["rule"] == rule) == uids
    assert res["trace"]["search"]["truncated"] is c.get("expected_truncated", False)
    if not c.get("expected_truncated"):
        assert oracle_total(cart, rs, facts) == res["total"]          # brute force agrees


@pytest.mark.parametrize("c", CARTS, ids=[c["id"] for c in CARTS])
def test_golden_repeatable(c):
    first = canonical_json(run(c)[3])
    for _ in range(10):
        assert canonical_json(run(c)[3]) == first
