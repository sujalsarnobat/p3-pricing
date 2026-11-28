from uuid import uuid4
import copy
import pytest
from app.engine.compile import compile_rules
from app.engine.model import ValidationFailure
from app.engine.simulate import parse_request, simulate_quotes


@pytest.mark.parametrize('body', [
    {'last_n': 1}, {'rules': [], 'version': 1, 'last_n': 1},
    {'version': True, 'last_n': 1}, {'rules': []},
    {'rules': [], 'last_n': 201}, {'rules': [], 'last_n': True},
    {'rules': [], 'quote_ids': ['bad']},
    {'rules': [], 'last_n': 1, 'quote_ids': []},
])
def test_invalid_selectors(body):
    with pytest.raises(ValidationFailure):
        parse_request(body)


def test_selectors():
    qid = uuid4()
    assert parse_request({'rules': [], 'quote_ids': [str(qid)]}) == [qid]
    assert parse_request({'version': 1, 'last_n': 200}) is None
    with pytest.raises(ValidationFailure):
        parse_request({'rules': [], 'quote_ids': [str(qid)] * 2})


def test_simulation_uses_historical_facts_and_does_not_mutate():
    lines = [{'line_id':'l1','sku':'SHIRT','category':'apparel','unit_price':2000,'qty':2}]
    rows = [{'id':uuid4(),'version':1,'cart':lines,'total':4000,
             'facts':{'visit_number':3,'branch_id':'b4','blocked_offers':[]}},
            {'id':uuid4(),'version':1,'cart':lines,'total':4000,
             'facts':{'visit_number':3,'branch_id':'b4','blocked_offers':['O']}},
            {'id':uuid4(),'version':1,'cart':lines,'total':3500,
             'facts':{'visit_number':2,'branch_id':'b4','blocked_offers':[]}}]
    before = copy.deepcopy(rows)
    draft = compile_rules([{'id':'O','type':'order_threshold','min_spend':0,'amount':500,
        'conditions':{'nth_visit':{'n':3,'mode':'eq'}},'limits':{'once_per_customer_days':30}}], 0)
    result = simulate_quotes(rows, draft)
    assert [r['delta'] for r in result['quotes']] == [-500,0,500]
    assert result['aggregate'] == {'count':3,'old_total':11500,'new_total':11500,
        'delta':0,'increased':1,'decreased':1,'unchanged':1,'truncated':0}
    assert rows == before
    assert simulate_quotes(rows, draft) == result


def test_empty_simulation():
    result = simulate_quotes([], compile_rules([], 7))
    assert result['version'] == 7
    assert result['quotes'] == []
    assert result['aggregate']['count'] == result['aggregate']['delta'] == 0
