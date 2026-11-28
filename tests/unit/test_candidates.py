import random

from app.engine.candidates import all_candidates, candidates_for_rule
from app.engine.compile import compile_rules
from app.engine.model import build_cart

SHIRT, JEANS, CAP, SOCKS = ("SHIRT", "apparel", 2000), ("JEANS", "apparel", 5000), \
    ("CAP", "accessories", 1000), ("SOCKS", "accessories", 500)
T_SHIRT = {"skus": ["SHIRT"]}
T_CAP = {"skus": ["CAP"]}
T_APPAREL = {"categories": ["apparel"]}


def cart(*items):
    """items: (item, qty) pairs or items; one line each."""
    lines = []
    for i, it in enumerate(items):
        (sku, cat, price), qty = (it if isinstance(it[0], tuple) else (it, 1))
        lines.append({"line_id": f"l{i}", "sku": sku, "category": cat, "unit_price": price, "qty": qty})
    return build_cart(lines).units


def rule(**kw):
    kw.setdefault("id", "r")
    return compile_rules([kw], 1).rules[0]


def test_percent_per_unit_and_half_up():
    units = cart((SHIRT, 2), CAP)
    apps = candidates_for_rule(rule(type="percent_off", target=T_SHIRT, percent=40), units)
    assert [(a.unit_indices, a.saving) for a in apps] == [((0,), 800), ((1,), 800)]
    tiny = cart((("X", "c", 5), 1))
    a = candidates_for_rule(rule(type="percent_off", target={"skus": ["X"]}, percent=50), tiny)
    assert a[0].saving == 3                      # 2.5 rounds half-up


def test_zero_saving_dropped():
    units = cart((("X", "c", 1), 1))
    assert candidates_for_rule(rule(type="percent_off", target={"skus": ["X"]}, percent=10), units) == []


def test_fixed_capped_at_price():
    units = cart((SOCKS, 3))
    apps = candidates_for_rule(rule(type="fixed_off", target={"skus": ["SOCKS"]}, amount=300), units)
    assert [a.saving for a in apps] == [300, 300, 300]
    apps = candidates_for_rule(rule(type="fixed_off", target={"skus": ["SOCKS"]}, amount=800), units)
    assert [a.saving for a in apps] == [500, 500, 500]


def bogo_apparel():
    return rule(type="bogo", buy={"target": T_APPAREL, "qty": 2}, get={"target": T_APPAREL, "qty": 1})


def test_bogo_same_target_free_cheapest_of_chunk():
    units = cart(SHIRT, JEANS, SHIRT)
    apps = candidates_for_rule(bogo_apparel(), units)
    assert len(apps) == 1
    a = apps[0]
    assert a.unit_indices == (0, 1, 2) and a.saving == 2000
    assert a.unit_savings == (0, 0, 2000)       # SHIRT#2 (index 2) is the free one


def test_bogo_chunks():
    for n, expected in [(2, 0), (3, 1), (4, 1), (5, 1), (6, 2)]:
        units = cart((SHIRT, n))
        apps = candidates_for_rule(bogo_apparel(), units)
        assert len(apps) == expected
        masks = [a.mask for a in apps]
        assert all(m1 & m2 == 0 for i, m1 in enumerate(masks) for m2 in masks[i + 1:])


def test_bogo_different_targets_a1():
    units = cart((SHIRT, 2), CAP)
    r = rule(type="bogo", buy={"target": T_SHIRT, "qty": 2}, get={"target": T_CAP, "qty": 1})
    apps = candidates_for_rule(r, units)
    assert len(apps) == 1
    assert apps[0].unit_indices == (0, 1, 2) and apps[0].unit_savings == (0, 0, 1000)


def test_bogo_different_targets_counts_and_cheapest_get_first():
    cheap, mid, dear = ("C1", "acc", 100), ("C2", "acc", 200), ("C3", "acc", 300)
    units = cart((SHIRT, 4), cheap, mid, dear)
    r = rule(type="bogo", buy={"target": T_SHIRT, "qty": 2}, get={"target": {"categories": ["acc"]}, "qty": 1})
    apps = candidates_for_rule(r, units)
    assert len(apps) == 2
    assert sorted(a.saving for a in apps) == [100, 200]       # cheapest caps are the free ones
    # only 1 get unit available -> min(2 buy sets, 1 get set) = 1 app
    units = cart((SHIRT, 4), CAP)
    assert len(candidates_for_rule(r, units)) == 0            # CAP is not in category 'acc'


def test_bogo_get_excludes_units_in_buy_pool():
    units = cart((SHIRT, 3))
    r = rule(type="bogo", buy={"target": T_APPAREL, "qty": 1}, get={"target": T_SHIRT, "qty": 1})
    assert candidates_for_rule(r, units) == []                # every SHIRT is already a 'buy' unit


def bundle(price=2500, comps=None):
    comps = comps or [{"target": T_SHIRT, "qty": 1}, {"target": T_CAP, "qty": 1}]
    return rule(type="bundle", components=comps, price=price)


def test_bundle_basic_and_spread_of_saving():
    units = cart(SHIRT, CAP)
    apps = candidates_for_rule(bundle(2500), units)
    assert len(apps) == 1 and apps[0].saving == 500
    assert apps[0].unit_savings == (333, 167)                 # spread(500, [2000, 1000])


def test_bundle_twice_missing_and_no_saving():
    assert len(candidates_for_rule(bundle(2500), cart((SHIRT, 2), (CAP, 2)))) == 2
    assert candidates_for_rule(bundle(2500), cart(SHIRT)) == []           # CAP missing
    assert candidates_for_rule(bundle(3000), cart(SHIRT, CAP)) == []      # price == sum
    assert candidates_for_rule(bundle(9000), cart(SHIRT, CAP)) == []      # price > sum


def test_bundle_multi_qty_a5():
    units = cart((SHIRT, 2), (CAP, 2))
    r = bundle(4000, [{"target": T_SHIRT, "qty": 2}, {"target": T_CAP, "qty": 2}])
    apps = candidates_for_rule(r, units)
    assert len(apps) == 1 and apps[0].saving == 2000 and sum(apps[0].unit_savings) == 2000


def test_bundle_earlier_component_pool_not_reused():
    r = bundle(1000, [{"target": T_APPAREL, "qty": 1}, {"target": T_SHIRT, "qty": 1}])
    assert candidates_for_rule(r, cart((SHIRT, 2))) == []


def test_all_candidates_sorted_and_deterministic():
    raw = [
        {"id": "X", "type": "bogo", "buy": {"target": T_SHIRT, "qty": 2}, "get": {"target": T_CAP, "qty": 1}},
        {"id": "Y", "type": "percent_off", "target": T_SHIRT, "percent": 40},
        {"id": "Z", "type": "fixed_off", "target": T_CAP, "amount": 100, "priority": 5},
    ]
    units = cart((SHIRT, 2), CAP)
    rules = list(compile_rules(raw, 1).rules)
    got = all_candidates(rules, units)
    assert [(a.rule_id, a.saving) for a in got] == [("X", 1000), ("Y", 800), ("Y", 800), ("Z", 100)]
    assert got == sorted(got, key=lambda a: a.key)
    rng = random.Random(3)
    for _ in range(20):
        rng.shuffle(rules)
        assert all_candidates(rules, units) == got


def test_savings_always_sum_and_mask_matches():
    units = cart((SHIRT, 3), JEANS, (CAP, 2), (SOCKS, 3))
    raw = [
        {"id": "a", "type": "percent_off", "target": T_APPAREL, "percent": "33.33"},
        {"id": "b", "type": "fixed_off", "target": {"any": True}, "amount": 700},
        {"id": "c", "type": "bogo", "buy": {"target": T_APPAREL, "qty": 2}, "get": {"target": T_APPAREL, "qty": 1}},
        {"id": "d", "type": "bundle", "price": 2500, "components": [{"target": T_SHIRT, "qty": 1}, {"target": T_CAP, "qty": 1}]},
    ]
    apps = all_candidates(compile_rules(raw, 1).rules, units)
    assert apps
    for a in apps:
        assert sum(a.unit_savings) == a.saving > 0
        assert all(s >= 0 for s in a.unit_savings)
        assert a.mask == sum(1 << i for i in a.unit_indices)
        assert list(a.unit_indices) == sorted(a.unit_indices)
