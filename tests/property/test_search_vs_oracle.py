from hypothesis import HealthCheck, given, settings, strategies as st

from app.engine.compile import compile_rules
from app.engine.model import Facts, build_cart
from app.engine.price import price
from harness.oracle import oracle_total
from tests.helpers import check_invariants

CATALOG = [("SHIRT", "apparel", 2000), ("JEANS", "apparel", 5000), ("CAP", "accessories", 1000),
           ("SOCKS", "accessories", 500)]
TARGETS = [{"skus": ["SHIRT"]}, {"skus": ["JEANS"]}, {"skus": ["CAP"]}, {"skus": ["SOCKS"]},
           {"categories": ["apparel"]}, {"categories": ["accessories"]}, {"any": True}]
target = st.sampled_from(TARGETS)
group = st.sampled_from([None, None, "g1", "g2"])
prio = st.integers(0, 3)
max_uses = st.sampled_from([None, None, None, 1, 2])


@st.composite
def item_rule(draw):
    kind = draw(st.sampled_from(["percent_off", "fixed_off", "bogo", "bundle"]))
    r = {"type": kind, "priority": draw(prio), "group": draw(group), "max_uses_per_order": draw(max_uses)}
    if kind == "percent_off":
        r.update(target=draw(target), percent=draw(st.sampled_from([5, 10, "12.5", 25, "33.33", 50])))
    elif kind == "fixed_off":
        r.update(target=draw(target), amount=draw(st.integers(1, 1500)))
    elif kind == "bogo":
        r.update(buy={"target": draw(target), "qty": draw(st.integers(1, 2))},
                 get={"target": draw(target), "qty": draw(st.integers(1, 2))})
    else:
        r.update(components=[{"target": draw(target), "qty": draw(st.integers(1, 2))} for _ in range(draw(st.integers(1, 2)))],
                 price=draw(st.integers(500, 7000)))
    return r


@st.composite
def order_rule(draw):
    r = {"type": "order_threshold", "priority": draw(prio), "group": draw(st.sampled_from([None, None, "o1"])),
         "min_spend": draw(st.integers(0, 9000))}
    if draw(st.booleans()):
        r["percent"] = draw(st.sampled_from([5, 10, 20]))
    else:
        r["amount"] = draw(st.integers(1, 1500))
    return r


@st.composite
def scenario(draw):
    rules = draw(st.lists(st.one_of(item_rule(), order_rule()), min_size=0, max_size=6))
    for i, r in enumerate(rules):
        r["id"] = f"r{i}"
    n_lines = draw(st.integers(1, 4))
    lines = []
    for i in range(n_lines):
        sku, cat, p = draw(st.sampled_from(CATALOG))
        lines.append({"line_id": f"l{i}", "sku": sku, "category": cat, "unit_price": p, "qty": draw(st.integers(1, 3))})
    return rules, lines


@settings(max_examples=400, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(scenario())
def test_search_matches_oracle(sc):
    rules, lines = sc
    rs = compile_rules(rules, 1)
    cart = build_cart(lines)
    if len(cart.units) > 8:
        return
    res = price(cart, rs, Facts(), max_nodes=10**9)
    check_invariants(res)
    assert res["trace"]["search"]["truncated"] is False
    assert res["total"] == oracle_total(cart, rs, Facts())
