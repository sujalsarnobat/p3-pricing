import os
from uuid import uuid4
import pytest

URL = os.getenv('LIVE_API_URL')


@pytest.mark.skipif(not URL, reason='Set LIVE_API_URL to run against PostgreSQL stack')
def test_repeated_cart_is_still_two_persisted_quotes():
    import httpx
    with httpx.Client(base_url=URL, timeout=15) as c:
        body = {'customer_id':str(uuid4()), 'branch_id':'b4', 'lines':[
            {'line_id':str(uuid4()),'sku':'SHIRT','category':'apparel','unit_price':2000,'qty':1}]}
        first = c.post('/quotes',json=body)
        second = c.post('/quotes',json=body)
        first.raise_for_status(); second.raise_for_status()
        a,b = first.json(),second.json()
        assert first.headers['X-Pricing-Cache']=='MISS'
        # Cache-disabled deployments are also supported.
        assert second.headers['X-Pricing-Cache'] in ('HIT','MISS')
        assert a['id'] != b['id'] and a['result_hash']==b['result_hash']
        for q in (a,b):
            stored = c.get('/quotes/'+q['id']); stored.raise_for_status()
            assert stored.json()==q
            replay = c.get('/quotes/'+q['id']+'/replay'); replay.raise_for_status()
            assert replay.json()['match'] is True
