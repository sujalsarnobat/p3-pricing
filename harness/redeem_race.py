from concurrent.futures import ThreadPoolExecutor
from harness.common import *

def run():
    with session() as c:
        offer='race-'+str(uuid4()); v=install(c,[{'id':offer,'type':'order_threshold','min_spend':0,'amount':500,'limits':{'once_per_customer_days':30}}]); b=body()
        def post(i,path,payload=None): return request(c,'POST',path,payload,URLS[i%2])
        with ThreadPoolExecutor(max_workers=32) as ex:
            qs=list(ex.map(lambda i:post(i,'/quotes',b),range(200))); assert all(q['total']==500 and q['version']==v for q in qs)
            rs=list(ex.map(lambda i:post(i,f"/quotes/{qs[i]['id']}/redeem"),range(200)))
        winners=[r for r in rs if r['quote']['total']==500]; assert len(winners)==1
        w=winners[0]
        for r in rs:
            check(r['quote']['result'])
            if r!=w:
                assert r['quote']['total']==1000 and offer in r['lost_offers']
                assert {'rule':offer,'reason':'once_per_30_days_claimed'} in r['quote']['result']['trace']['rejected']
        assert sql(f"SELECT count(*) FROM claims WHERE customer_id='{b['customer_id']}' AND offer_id='{offer}' AND status='RESERVED'")=='1'
        with ThreadPoolExecutor(max_workers=20) as ex:
            same=list(ex.map(lambda i:post(i,f"/quotes/{w['quote_id']}/redeem"),range(20)))
        assert all(r['redemption_id']==w['redemption_id'] for r in same)
        post(0,f"/redemptions/{w['redemption_id']}/release")
        q=post(1,'/quotes',b); assert q['total']==500; r=post(1,f"/quotes/{q['id']}/redeem")
        # Expire the reservation in the database to exercise TTL without a 15 minute wait.
        sql(f"UPDATE claims SET expires_at=now()-interval '1 second' WHERE redemption_id='{r['redemption_id']}'; UPDATE redemptions SET expires_at=now()-interval '1 second' WHERE id='{r['redemption_id']}'")
        q=post(0,'/quotes',b); assert q['total']==500; r=post(0,f"/quotes/{q['id']}/redeem"); assert r['quote']['total']==500
        post(0,f"/redemptions/{r['redemption_id']}/confirm"); post(1,f"/redemptions/{r['redemption_id']}/confirm")
        assert post(1,'/quotes',b)['total']==1000
    print('200 concurrent redeems: 1 winner, 199 repriced; release, simulated expiry, confirm and idempotency pass')
if __name__=='__main__': run()
