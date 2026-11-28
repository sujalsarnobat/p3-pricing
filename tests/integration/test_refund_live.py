import os
import pytest

URL = os.getenv('LIVE_API_URL')

@pytest.mark.skipif(not URL, reason='Set LIVE_API_URL to run against PostgreSQL stack')
def test_refund_uses_persisted_quote():
    import httpx
    with httpx.Client(base_url=URL, timeout=10) as c:
        q = c.post('/quotes', json={'customer_id':'refund-test','branch_id':'b4',
            'lines':[{'line_id':'l1','sku':'SHIRT','category':'apparel','unit_price':2000,'qty':2}]})
        q.raise_for_status(); q=q.json()
        path = f"/quotes/{q['id']}/lines/l1/refund"
        r = c.get(path); r.raise_for_status()
        assert r.json()['refund'] == q['result']['lines'][0]['net']
        assert c.get(path, params={'qty':3}).status_code == 422
        assert c.get(path.replace('/l1/','/missing/')).status_code == 404
