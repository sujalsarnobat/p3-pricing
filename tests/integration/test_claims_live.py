import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import pytest
import time

URL=os.getenv('LIVE_API_URL')
@pytest.mark.skipif(not URL,reason='Set LIVE_API_URL to run against PostgreSQL stack')
def test_claim_race():
    import httpx
    urls=[URL,os.getenv('LIVE_API_URL_2',URL)]
    with httpx.Client(timeout=60) as c:
        def post(path,body=None,base=URL):
            r=c.post(base+path,json=body); r.raise_for_status(); return r.json()
        old=c.get(URL+'/rulesets/current').json()['version']
        offer='race-'+str(uuid4())
        version=post('/rulesets',{'rules':[{'id':offer,'type':'order_threshold','min_spend':0,'amount':500,'limits':{'once_per_customer_days':30}}]})['version']
        try:
            post(f'/rulesets/{version}/publish')
            for base in urls:
                for _ in range(50):
                    if c.get(base+'/readyz').json().get('version')==version: break
                    time.sleep(.1)
                else: pytest.fail('Replica did not refresh')
            body={'customer_id':str(uuid4()),'branch_id':'b4','lines':[{'line_id':'l1','sku':'CAP','category':'accessories','unit_price':1000,'qty':1}]}
            with ThreadPoolExecutor(max_workers=32) as ex:
                quotes=list(ex.map(lambda i:post('/quotes',body,urls[i%2]),range(200)))
                assert all(q['total']==500 for q in quotes)
                results=list(ex.map(lambda i:post('/quotes/'+quotes[i]['id']+'/redeem',base=urls[i%2]),range(200)))
                winners=[r for r in results if r['quote']['total']==500]
                assert len(winners)==1
                assert all(r['quote']['total']==1000 and offer in r['lost_offers'] for r in results if r not in winners)
                w=winners[0]
                assert post('/quotes/'+w['quote_id']+'/redeem')['redemption_id']==w['redemption_id']
                post('/redemptions/'+w['redemption_id']+'/release')
                q=post('/quotes',body); assert q['total']==500
                r=post('/quotes/'+q['id']+'/redeem')
                post('/redemptions/'+r['redemption_id']+'/confirm')
                post('/redemptions/'+r['redemption_id']+'/confirm')
                assert post('/quotes',body)['total']==1000
        finally:
            post(f'/rulesets/{old}/publish')
