import random

from hypothesis import HealthCheck, given, settings

from app.engine.compile import compile_rules
from app.engine.model import Facts, build_cart
from app.engine.price import price
from app.engine.trace import canonical_json, result_hash
from tests.helpers import check_invariants
from tests.property.test_search_vs_oracle import scenario


def shuffled_copy(rules, rng):
    out = []
    for r in rules:
        items = list(r.items())
        rng.shuffle(items)
        out.append(dict(items))
    rng.shuffle(out)
    return out


@settings(max_examples=150, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(scenario())
def test_same_cart_50x_and_rule_order_independent(sc):
    rules, lines = sc
    cart = build_cart(lines)
    base = price(cart, compile_rules(rules, 3), Facts())
    check_invariants(base)
    base_json = canonical_json(base)
    for _ in range(50):
        assert canonical_json(price(cart, compile_rules(rules, 3), Facts())) == base_json
    rng = random.Random(len(base_json))
    for _ in range(5):
        again = price(cart, compile_rules(shuffled_copy(rules, rng), 3), Facts())
        assert canonical_json(again) == base_json
        assert result_hash(again) == result_hash(base)


@settings(max_examples=100, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(scenario())
def test_truncated_runs_are_deterministic_and_valid(sc):
    rules, lines = sc
    cart = build_cart(lines)
    rs = compile_rules(rules, 1)
    full = price(cart, rs, Facts())
    small = [price(cart, rs, Facts(), max_nodes=2) for _ in range(3)]
    for r in small:
        check_invariants(r)
    assert small[0] == small[1] == small[2]
    assert small[0]["total"] >= full["total"]          # never better than the optimum
