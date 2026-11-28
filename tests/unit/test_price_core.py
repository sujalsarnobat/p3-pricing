import json
import random

from app.engine.compile import compile_rules
from app.engine.model import Facts, build_cart
from app.engine.price import price
from app.engine.trace import canonical_json
from tests.helpers import CAP, JEANS, SHIRT, SOCKS, T, applied_ids, make_lines, rejected, run


def pct(id, target, p, **kw):
    return {"id": id, "type": "percent_off", "target": T[target], "percent": p, **kw}


def test_a1_greedy_wrong():
    rules = [{"id": "X", "type": "bogo", "buy": {"target": T["shirt"], "qty": 2}, "get": {"target": T["cap"], "qty": 1}},
             pct("Y", "shirt", 40)]
    res = run(rules, (SHIRT, 2), CAP)
    assert res["total"] == 3400 and applied_ids(res) == ["Y"]
    assert rejected(res) == {"X": "worse_total"}
    assert res["trace"]["search"]["truncated"] is False


def test_a2_bundle_vs_singles():
    rules = [{"id": "B", "type": "bundle", "price": 2000,
              "components": [{"target": T["shirt"], "qty": 1}, {"target": T["cap"], "qty": 1}]},
             pct("V", "shirt", 40), {"id": "W", "type": "fixed_off", "target": T["cap"], "amount": 300}]
    assert run(rules, SHIRT, CAP)["total"] == 1900


def test_a3_item_rule_would_kill_threshold():
    rules = [pct("I", "jeans", 5), {"id": "T", "type": "order_threshold", "min_spend": 10000, "percent": 10}]
    res = run(rules, (JEANS, 2))
    assert res["total"] == 9000 and applied_ids(res) == ["T"]
    assert rejected(res) == {"I": "worse_total"}


def test_a4_group_priority_trap():
    rules = [pct("P", "shirt", 5, priority=10, group="g"), pct("Q", "shirt", 25, priority=1, group="g")]
    res = run(rules, (SHIRT, 2))
    assert res["total"] == 3000 and applied_ids(res) == ["Q"]
    assert rejected(res) == {"P": "exclusive_with:Q"}


def test_a5_bundle_vs_two_singles():
    rules = [{"id": "BIG", "type": "bundle", "price": 4000,
              "components": [{"target": T["shirt"], "qty": 2}, {"target": T["cap"], "qty": 2}]},
             pct("S", "shirt", 50), {"id": "C", "type": "fixed_off", "target": T["cap"], "amount": 500}]
    assert run(rules, (SHIRT, 2), (CAP, 2))["total"] == 3000


def test_a6_bogo_vs_singles():
    rules = [{"id": "B", "type": "bogo", "buy": {"target": T["apparel"], "qty": 2}, "get": {"target": T["apparel"], "qty": 1}},
             pct("S", "shirt", 40), pct("J", "jeans", 20)]
    assert run(rules, JEANS, (SHIRT, 2))["total"] == 6400


def test_spread_of_order_discount_1000_over_3():
    rules = [{"id": "O", "type": "order_threshold", "min_spend": 3000, "amount": 1000}]
    items = [("A", "c", 1000), ("B", "c", 1000), ("C", "c", 1000)]
    res = run(rules, *items)
    assert res["total"] == 2000
    assert [l["order_discount"] for l in res["lines"]] == [333, 333, 334]
    assert [l["net"] for l in res["lines"]] == [667, 667, 666]


def test_spread_weighted_lines():
    rules = [{"id": "O", "type": "order_threshold", "min_spend": 0, "amount": 1000}]
    res = run(rules, ("A", "c", 100), ("B", "c", 200), ("C", "c", 700))
    assert [l["order_discount"] for l in res["lines"]] == [100, 200, 700] and res["total"] == 0


def test_item_and_order_discounts_combine_per_line():
    rules = [pct("P", "shirt", 10), {"id": "O", "type": "order_threshold", "min_spend": 1000, "amount": 301}]
    res = run(rules, SHIRT, CAP)           # items: shirt -200 -> net 2800; order 301 over [1800, 1000]
    assert res["total"] == 3000 - 200 - 301
    assert [l["item_discount"] for l in res["lines"]] == [200, 0]
    assert sum(l["order_discount"] for l in res["lines"]) == 301


def test_tiebreak_priority_then_id():
    rules = [pct("A", "shirt", 10, priority=1), pct("B", "shirt", 10, priority=2)]
    assert applied_ids(run(rules, SHIRT)) == ["B"]
    rules = [pct("B", "shirt", 10), pct("A", "shirt", 10)]
    assert applied_ids(run(rules, SHIRT)) == ["A"]


def test_exclusive_groups_different_groups_stack_on_different_units():
    rules = [pct("P", "shirt", 10, group="g1"), pct("Q", "jeans", 10, group="g2")]
    res = run(rules, SHIRT, JEANS)
    assert sorted(applied_ids(res)) == ["P", "Q"] and res["total"] == 7000 - 200 - 500


def test_conditions_and_once_per():
    nth = {"id": "N", "type": "order_threshold", "min_spend": 0, "percent": 10,
           "conditions": {"nth_visit": {"n": 3, "mode": "eq"}}}
    res = run([nth], ("X", "c", 5000), facts={"visit_number": 3})
    assert res["total"] == 4500
    res = run([nth], ("X", "c", 5000), facts={"visit_number": 2})
    assert res["total"] == 5000 and rejected(res) == {"N": "condition_failed:nth_visit"}
    once = {"id": "O", "type": "order_threshold", "min_spend": 0, "amount": 500, "limits": {"once_per_customer_days": 30}}
    assert run([once], ("X", "c", 5000), facts={"blocked_offers": ["O"]})["total"] == 5000
    res = run([once], ("X", "c", 5000), facts={"blocked_offers": ["O"]})
    assert rejected(res) == {"O": "once_per_30_days_claimed"}
    assert run([once], ("X", "c", 5000))["total"] == 4500


def test_below_min_spend_and_no_match():
    rules = [{"id": "O", "type": "order_threshold", "min_spend": 99999, "percent": 10}, pct("Z", "cap", 10)]
    res = run(rules, SHIRT)
    assert rejected(res) == {"O": "below_min_spend"}      # Z not relevant (no CAP in cart)
    res = run([pct("Z", "any", 10), {"id": "E", "type": "bundle", "price": 1,
              "components": [{"target": T["shirt"], "qty": 1}, {"target": T["cap"], "qty": 1}]}], SHIRT)
    assert rejected(res) == {"E": "no_match"}


def test_max_uses_per_order():
    res = run([pct("P", "shirt", 40, max_uses_per_order=1)], (SHIRT, 2))
    assert res["total"] == 3200 and res["trace"]["search"]["components"] == 1


def test_no_rules_and_single_unit():
    res = run([], SHIRT)
    assert res["total"] == 2000 and res["trace"]["applied"] == [] and res["trace"]["version"] == 1


def test_decomposition_splits_independent_units():
    items = [(f"S{i}", "c", 1000) for i in range(30)]
    rules = [{"id": f"r{i}", "type": "percent_off", "target": {"skus": [f"S{i}"]}, "percent": 10} for i in range(30)]
    res = run(rules, *items)
    assert res["trace"]["search"]["components"] == 30 and res["total"] == 30 * 900
    assert res["trace"]["search"]["nodes"] < 200


def test_truncated_search_is_valid_and_deterministic():
    rules = [pct(f"p{i}", "apparel", 5 + i) for i in range(6)] + [
        {"id": "B", "type": "bogo", "buy": {"target": T["apparel"], "qty": 2}, "get": {"target": T["apparel"], "qty": 1}}]
    a = run(rules, (SHIRT, 5), (JEANS, 2), max_nodes=3)
    b = run(rules, (SHIRT, 5), (JEANS, 2), max_nodes=3)
    assert a["trace"]["search"]["truncated"] is True and a == b
    full = run(rules, (SHIRT, 5), (JEANS, 2))
    assert full["trace"]["search"]["truncated"] is False and full["total"] <= a["total"]


def test_shuffled_rules_and_repeats_give_identical_json():
    raw = [pct("p1", "apparel", 10), pct("p2", "shirt", 15, group="g"), pct("p3", "shirt", 15, group="g"),
           {"id": "B", "type": "bogo", "buy": {"target": T["apparel"], "qty": 2}, "get": {"target": T["apparel"], "qty": 1}},
           {"id": "O", "type": "order_threshold", "min_spend": 5000, "percent": 5}]
    cart = build_cart(make_lines((SHIRT, 3), JEANS, CAP))
    base = canonical_json(price(cart, compile_rules(raw, 4), Facts()))
    rng = random.Random(7)
    for _ in range(25):
        shuffled = raw[:]
        rng.shuffle(shuffled)
        assert canonical_json(price(cart, compile_rules(shuffled, 4), Facts())) == base
    json.loads(base)


def test_duplicate_sku_lines_number_units_across_lines():
    res = run([pct("Y", "shirt", 50)], SHIRT, CAP, SHIRT)
    assert res["trace"]["applied"][0]["units"] == ["SHIRT#1", "SHIRT#2"]
    assert [l["item_discount"] for l in res["lines"]] == [1000, 0, 1000]
