import pytest
from app.engine.compile import compile_rules
from app.engine.model import Facts, build_cart
from app.engine.price import price
from app.engine.replay import digest, replay_quote

LINES = [{'line_id':'l1','sku':'SHIRT','category':'apparel','unit_price':2000,'qty':2}]
RULE = {'id':'O','type':'order_threshold','min_spend':0,'amount':500,
        'conditions':{'nth_visit':{'n':3,'mode':'eq'}},
        'limits':{'once_per_customer_days':30}}

@pytest.mark.parametrize('blocked', [[], ['O']])
@pytest.mark.parametrize('budget', [1, 20000])
def test_replay_historical_facts_and_version(blocked, budget):
    old = compile_rules([RULE], 1)
    facts = {'visit_number':3,'branch_id':'b4','month':'2026-11',
             'blocked_offers':blocked,'search_max_nodes':budget}
    result = price(build_cart(LINES), old, Facts.from_dict(facts), budget)
    row = {'cart':LINES,'facts':facts,'version':1,'result_hash':digest(result)}
    new = compile_rules([], 2)
    assert replay_quote(row, old)['match']
    assert replay_quote(row, old)['replay'] == result
    with pytest.raises(ValueError):
        replay_quote(row, new)
    assert not replay_quote({**row,'result_hash':'wrong'}, old)['match']
