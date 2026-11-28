"""Opt-in live test: LIVE_API_URL=http://localhost:8081 pytest ..."""
import os
import pytest

URL = os.getenv('LIVE_API_URL')
@pytest.mark.skipif(not URL, reason='Set LIVE_API_URL to run against PostgreSQL stack')
def test_replay_after_publish():
    import httpx
    with httpx.Client(base_url=URL, timeout=10) as c:
        original = c.get('/rulesets/current'); original.raise_for_status()
        old_version = original.json()['version']
        try:
            q = c.post('/quotes', json={'customer_id':'replay-test','branch_id':'b4',
                'lines':[{'line_id':'l1','sku':'SHIRT','category':'apparel','unit_price':2000,'qty':2}]})
            q.raise_for_status(); q = q.json()
            r = c.post('/rulesets',json={'rules':[]}); r.raise_for_status()
            c.post(f"/rulesets/{r.json()['version']}/publish").raise_for_status()
            replay = c.get(f"/quotes/{q['id']}/replay"); replay.raise_for_status()
            assert replay.json()['match'] is True
            assert replay.json()['replay'] == q['result']
        finally:
            c.post(f'/rulesets/{old_version}/publish').raise_for_status()
