import random
from decimal import Decimal

import pytest

from app.engine.compile import compile_rules
from app.engine.model import ValidationFailure

SHIRT = {"skus": ["SHIRT"]}
APPAREL = {"categories": ["apparel"]}


def rules():
    return [
        {"id": "pct", "type": "percent_off", "target": SHIRT, "percent": "12.5", "priority": 3},
        {"id": "fix", "type": "fixed_off", "target": {"skus": ["SOCKS"]}, "amount": 300},
        {"id": "bogo", "type": "bogo", "buy": {"target": APPAREL, "qty": 2},
         "get": {"target": APPAREL, "qty": 1}},
        {"id": "bun", "type": "bundle", "price": 2500,
         "components": [{"target": SHIRT, "qty": 1}, {"target": {"skus": ["CAP"]}, "qty": 1}]},
        {"id": "any", "type": "percent_off", "target": {"any": True}, "percent": 5},
        {"id": "ord", "type": "order_threshold", "min_spend": 10000, "percent": 10,
         "conditions": {"nth_visit": {"n": 3, "mode": "eq"}},
         "limits": {"once_per_customer_days": 30}},
    ]


def errors_of(raw):
    with pytest.raises(ValidationFailure) as e:
        compile_rules(raw, 1)
    return e.value.errors


def test_compile_ok_and_bps():
    rs = compile_rules(rules(), 7)
    assert rs.version == 7
    assert [r.id for r in rs.rules] == sorted(r.id for r in rs.rules)
    by = {r.id: r for r in rs.rules}
    assert by["pct"].bps == 1250 and by["any"].bps == 500 and by["ord"].bps == 1000
    assert by["ord"].nth_visit == (3, "eq") and by["ord"].once_days == 30
    assert rs.offer_ids == frozenset({"ord"})


def test_index_contents():
    rs = compile_rules(rules(), 1)
    assert [r.id for r in rs.by_sku["SHIRT"]] == ["bun", "pct"]
    assert [r.id for r in rs.by_sku["CAP"]] == ["bun"]
    assert [r.id for r in rs.by_category["apparel"]] == ["bogo"]
    assert [r.id for r in rs.any_rules] == ["any"]
    assert [r.id for r in rs.order_rules] == ["ord"]


def test_relevant_rules():
    rs = compile_rules(rules(), 1)
    got = [r.id for r in rs.relevant_rules(["SHIRT"], ["apparel"])]
    assert got == ["any", "bogo", "bun", "ord", "pct"]          # sorted, deduped
    got = [r.id for r in rs.relevant_rules(["SOCKS"], ["accessories"])]
    assert got == ["any", "fix", "ord"]                           # any + order always relevant


def test_order_of_input_does_not_matter():
    a = rules()
    b = rules()
    random.Random(1).shuffle(b)
    ra, rb = compile_rules(a, 1), compile_rules(b, 1)
    assert ra.rules == rb.rules
    assert ra.by_sku == rb.by_sku


def test_decimal_percent_accepted():
    r = rules()[:1]
    r[0]["percent"] = Decimal("12.5")
    assert compile_rules(r, 1).rules[0].bps == 1250


def test_duplicate_ids():
    r = rules()
    r[1]["id"] = "pct"
    assert any("duplicate" in e for e in errors_of(r))


@pytest.mark.parametrize("mutate,needle", [
    (lambda r: r.update(type="nope"), "unknown type"),
    (lambda r: r.update(percent=101), "percent"),
    (lambda r: r.update(percent=12.5), "percent"),            # float rejected
    (lambda r: r.update(percent="1.234"), "percent"),         # >2 decimals
    (lambda r: r.pop("percent"), "percent"),
    (lambda r: r.update(priority="high"), "priority"),
    (lambda r: r.update(target={"skus": []}), "target"),
    (lambda r: r.update(target={"skus": ["A"], "any": True}), "target"),
    (lambda r: r.update(max_uses_per_order=0), "max_uses_per_order"),
    (lambda r: r.update(conditions={"nth_visit": {"n": 0, "mode": "eq"}}), "nth_visit"),
    (lambda r: r.update(conditions={"nth_visit": {"n": 2, "mode": "odd"}}), "nth_visit"),
    (lambda r: r.update(limits={"once_per_customer_days": 0}), "once_per_customer_days"),
])
def test_item_rule_validation(mutate, needle):
    r = {"id": "x", "type": "percent_off", "target": SHIRT, "percent": 10}
    mutate(r)
    assert any(needle in e for e in errors_of([r]))


@pytest.mark.parametrize("raw,needle", [
    ({"id": "x", "type": "fixed_off", "target": SHIRT, "amount": -1}, "amount"),
    ({"id": "x", "type": "fixed_off", "target": SHIRT, "amount": 10.5}, "amount"),
    ({"id": "x", "type": "fixed_off", "target": SHIRT, "amount": True}, "amount"),
    ({"id": "x", "type": "bogo", "buy": {"target": SHIRT, "qty": 0},
      "get": {"target": SHIRT, "qty": 1}}, "buy.qty"),
    ({"id": "x", "type": "bogo", "buy": {"target": SHIRT, "qty": 1}}, "get"),
    ({"id": "x", "type": "bundle", "components": [], "price": 10}, "components"),
    ({"id": "x", "type": "bundle", "components": [{"target": SHIRT, "qty": 1}], "price": -1}, "price"),
    ({"id": "x", "type": "order_threshold", "min_spend": 0}, "exactly one"),
    ({"id": "x", "type": "order_threshold", "min_spend": 0, "percent": 5, "amount": 5}, "exactly one"),
    ({"id": "x", "type": "order_threshold", "percent": 5}, "min_spend"),
    ({"id": "", "type": "fixed_off", "target": SHIRT, "amount": 1}, "id"),
])
def test_other_validation(raw, needle):
    assert any(needle in e for e in errors_of([raw]))


def test_group_spanning_layers():
    r = [
        {"id": "a", "type": "percent_off", "target": SHIRT, "percent": 10, "group": "g"},
        {"id": "b", "type": "order_threshold", "min_spend": 0, "percent": 5, "group": "g"},
    ]
    assert any("spans" in e for e in errors_of(r))


def test_group_same_layer_ok():
    r = [
        {"id": "a", "type": "percent_off", "target": SHIRT, "percent": 10, "group": "g"},
        {"id": "b", "type": "percent_off", "target": SHIRT, "percent": 15, "group": "g"},
    ]
    assert len(compile_rules(r, 1).rules) == 2


def test_collects_all_errors_at_once():
    r = [
        {"id": "a", "type": "percent_off", "target": SHIRT, "percent": 500},
        {"id": "a", "type": "fixed_off", "target": SHIRT, "amount": -1},
        {"id": "c", "type": "wat"},
    ]
    assert len(errors_of(r)) >= 4


def test_not_a_list():
    assert errors_of({"id": "x"}) == ["rules: must be a list"]
    assert compile_rules([], 1).rules == ()
