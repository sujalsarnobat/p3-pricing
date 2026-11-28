import pytest

from app.engine.model import Facts, Rule, ValidationFailure, build_cart, condition_failure


def line(i, sku="SHIRT", cat="apparel", price=2000, qty=1):
    return {"line_id": f"l{i}", "sku": sku, "category": cat, "unit_price": price, "qty": qty}


def test_units_numbered_per_sku_across_lines():
    cart = build_cart([line(1, "SHIRT", qty=2), line(2, "CAP", "acc", 1000), line(3, "SHIRT", qty=1)])
    assert [u.uid for u in cart.units] == ["SHIRT#1", "SHIRT#2", "CAP#1", "SHIRT#3"]
    assert [u.index for u in cart.units] == [0, 1, 2, 3]
    assert [u.line_idx for u in cart.units] == [0, 0, 1, 2]
    assert cart.gross == 2000 * 3 + 1000


@pytest.mark.parametrize("bad", [
    [],
    "x",
    [line(1, qty=0)],
    [line(1, price=-1)],
    [line(1, price=10.5)],
    [line(1, price=True)],
    [line(1), line(1)],
    [{"line_id": "l1"}],
])
def test_bad_carts(bad):
    with pytest.raises(ValidationFailure):
        build_cart(bad)


def test_cart_limits():
    build_cart([line(i) for i in range(100)])
    with pytest.raises(ValidationFailure):
        build_cart([line(i) for i in range(101)])
    build_cart([line(1, qty=500)])
    with pytest.raises(ValidationFailure):
        build_cart([line(1, qty=501)])


def test_cart_collects_all_errors():
    with pytest.raises(ValidationFailure) as e:
        build_cart([line(1, qty=0), line(2, price=-5)])
    assert len(e.value.errors) == 2


def test_condition_failure():
    eq3 = Rule(id="r", type="order_threshold", nth_visit=(3, "eq"))
    assert condition_failure(eq3, Facts(visit_number=3)) is None
    assert condition_failure(eq3, Facts(visit_number=2)) == "nth_visit"
    every2 = Rule(id="r", type="order_threshold", nth_visit=(2, "every"))
    assert condition_failure(every2, Facts(visit_number=4)) is None
    assert condition_failure(every2, Facts(visit_number=3)) == "nth_visit"
    br = Rule(id="r", type="order_threshold", branch_in=frozenset({"b4"}))
    assert condition_failure(br, Facts(branch_id="b4")) is None
    assert condition_failure(br, Facts(branch_id="b9")) == "branch"
    assert condition_failure(Rule(id="r", type="order_threshold"), Facts()) is None


def test_facts_roundtrip():
    f = Facts.from_dict({"visit_number": 3, "blocked_offers": ["B", "A"], "branch_id": "b1"})
    assert f.to_dict()["blocked_offers"] == ["A", "B"]
    assert Facts.from_dict(None) == Facts()
