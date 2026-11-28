from app.store.claims import applied_offers, claim
from app.engine.compile import compile_rules
from unittest.mock import MagicMock


def test_applied_offers_only_limited():
    snapshot=compile_rules([{'id':'A','type':'order_threshold','min_spend':0,'amount':10,'limits':{'once_per_customer_days':30}}, {'id':'B','type':'order_threshold','min_spend':0,'amount':5}],1)
    assert applied_offers({'result':{'trace':{'applied':[{'rule':'A'},{'rule':'B'}]}}},snapshot)=={'A':30}


def test_claim_result():
    c=MagicMock()
    c.execute.return_value.fetchone.return_value=None
    assert not claim(c,'c','o',30,'r')
    c.execute.return_value.fetchone.return_value={'redemption_id':'r'}
    assert claim(c,'c','o',30,'r')
