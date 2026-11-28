"""Opt-in HTTP simulation test; leaves the published pointer unchanged."""
import os
import pytest

URL = os.getenv('LIVE_API_URL')


@pytest.mark.skipif(not URL, reason='Set LIVE_API_URL to run against PostgreSQL stack')
def test_simulation_read_only():
    import httpx
    with httpx.Client(base_url=URL, timeout=10) as c:
        q = c.post('/quotes', json={'customer_id':'simulation-test','branch_id':'b4',
            'lines':[{'line_id':'l1','sku':'SHIRT','category':'apparel','unit_price':2000,'qty':1}]})
        q.raise_for_status(); q = q.json()
        current = c.get('/rulesets/current'); current.raise_for_status()
        draft = c.post('/simulate', json={'rules':[], 'quote_ids':[q['id']]})
        draft.raise_for_status(); result = draft.json()
        assert result['aggregate']['new_total'] == 2000
        assert result['aggregate']['delta'] == 2000-q['total']
        assert result['version'] == 0
        same = c.post('/simulate', json={'version':q['version'], 'quote_ids':[q['id']]})
        same.raise_for_status(); assert same.json()['aggregate']['delta'] == 0
        latest = c.post('/simulate',json={'rules':[], 'last_n':1})
        latest.raise_for_status(); assert latest.json()['aggregate']['count'] == 1
        assert c.get('/rulesets/current').json()['version'] == current.json()['version']
        assert c.get(f"/quotes/{q['id']}").json() == q
