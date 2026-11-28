import json
from pathlib import Path
from harness.common import *
from app.engine.compile import compile_rules
from app.engine.model import Facts, build_cart
from app.engine.price import price

def run():
    carts=json.loads((Path(__file__).resolve().parents[1]/'tests/golden/carts.json').read_text())
    assert len(carts)==40
    with session() as c:
        for i,case in enumerate(carts):
            v=install(c,case['rules']); b=body(case['cart']); facts=case['facts']; customer=b['customer_id']
            if facts.get('visit_number',1)>1:
                sql(f"INSERT INTO customer_visits VALUES ('{customer}',to_char(now() AT TIME ZONE 'UTC','YYYY-MM'),{int(facts['visit_number'])-1})")
            if facts.get('blocked_offers'):
                q=request(c,'POST','/quotes',b)
                r=request(c,'POST',f"/quotes/{q['id']}/redeem")
                request(c,'POST',f"/redemptions/{r['redemption_id']}/confirm")
            q=request(c,'POST','/quotes',b,base=URLS[i%2]); r=q['result']; check(r)
            assert q['version']==r['trace']['version']==v
            if case.get('max_nodes'):
                # The API uses the server budget; verify its actual result as well as the tiny-budget fixture locally.
                snap=compile_rules(case['rules'],v); cart=build_cart(case['cart'])
                assert r==price(cart,snap,Facts.from_dict(q['facts']),q['facts']['search_max_nodes'])
                r=price(cart,snap,Facts.from_dict(q['facts']),case['max_nodes']); check(r)
            assert r['total']==case['expected_total'],case['id']
            assert sorted(a['rule'] for a in r['trace']['applied'])==case['expected_applied_rules'],case['id']
            if 'expected_rejected' in case: assert {a['rule']:a['reason'] for a in r['trace']['rejected']}==case['expected_rejected']
            for key,field in [('expected_line_order_discounts','order_discount'),('expected_line_item_discounts','item_discount')]:
                if key in case: assert [l[field] for l in r['lines']]==case[key]
            for rule,units in case.get('expected_trace_units',{}).items():
                assert next(a['units'] for a in r['trace']['applied'] if a['rule']==rule)==units
            assert r['trace']['search']['truncated']==case.get('expected_truncated',False)
            if 'greedy_total' in case: assert r['total']<case['greedy_total']
            print(case['id'],r['total'], 'vs greedy '+str(case['greedy_total']) if 'greedy_total' in case else '',flush=True)
    print('40 golden cases verified (39 live expected totals; tiny-budget case checked locally and API at configured budget)')
if __name__=='__main__': run()
