from dataclasses import replace
from app.engine.model import Facts, build_cart
from app.engine.compile import compile_rules
from app.engine.price import price
from app.pricing_cache import PricingCache

RULES = [{'id':'O','type':'fixed_off','target':{'any':True},'amount':200,
          'limits':{'once_per_customer_days':30},'conditions':{'nth_visit':{'n':1,'mode':'eq'},'branch_in':['b4']}}]
CART = build_cart([{'line_id':'l1','sku':'S','category':'C','unit_price':1000,'qty':1}])
FACTS = Facts(branch_id='b4',month='2026-11')
SNAP = compile_rules(RULES, 1)


def test_cache_preserves_exact_result_and_isolates_mutation():
    cache = PricingCache()
    expected = price(CART, SNAP, FACTS, 500)
    first, hit = cache.evaluate(CART, SNAP, FACTS, 500)
    assert not hit and first == expected
    first['trace']['applied'].clear()
    second, hit = cache.evaluate(CART, SNAP, FACTS, 500)
    assert hit and second == expected
    second['lines'].clear()
    assert cache.evaluate(CART, SNAP, FACTS, 500) == (expected, True)


def test_all_inputs_isolate_cache_entries():
    cache = PricingCache()
    assert cache.evaluate(CART, SNAP, FACTS, 500)[1] is False
    other_cart = build_cart([{'line_id':'other','sku':'S','category':'C','unit_price':900,'qty':1}])
    cases = [(other_cart, SNAP, FACTS, 500), (CART, compile_rules([],2), FACTS,500),
             (CART,SNAP,replace(FACTS,blocked_offers=frozenset({'O'})),500),
             (CART,SNAP,replace(FACTS,visit_number=2),500),
             (CART,SNAP,replace(FACTS,branch_id='b9'),500),
             (CART,SNAP,replace(FACTS,month='2026-12'),500), (CART,SNAP,FACTS,501)]
    for args in cases:
        assert cache.evaluate(*args) == (price(*args),False)
        assert cache.evaluate(*args) == (price(*args),True)


def test_lru_and_disable():
    cache = PricingCache(1)
    cache.evaluate(CART,SNAP,FACTS,500)
    cache.evaluate(CART,SNAP,FACTS,501)
    assert not cache.evaluate(CART,SNAP,FACTS,500)[1]
    disabled = PricingCache(0)
    assert not disabled.evaluate(CART,SNAP,FACTS,500)[1]
    assert not disabled.evaluate(CART,SNAP,FACTS,500)[1]
