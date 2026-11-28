from harness.gen_ruleset import generate as rules
from harness.gen_carts import generate as carts
from harness.load_p95 import percentile
from app.engine.compile import compile_rules
from app.engine.model import build_cart, Facts
from app.engine.price import price


def test_seeded_rules():
    a=rules(); assert a==rules() and len(a)==500
    assert len(compile_rules(a,1).rules)==500
    assert all(r['id'].startswith('b-') for r in rules(version_tag='b'))
    assert len({r['type'] for r in a})==5


def test_seeded_carts_and_budget():
    snap=compile_rules(rules(),1)
    for dense in (False,True):
        lines=carts(dense=dense); assert lines==carts(dense=dense) and len(lines)==30
        cart=build_cart(lines); facts=Facts(branch_id='b4')
        r=price(cart,snap,facts,500)
        assert r==price(cart,snap,facts,500)
        assert sum(l['net'] for l in r['lines'])==r['total']


def test_percentile():
    assert percentile(list(range(1,101)),95)==95
    assert percentile([3,1,2],50)==2
    assert percentile([],95) is None
