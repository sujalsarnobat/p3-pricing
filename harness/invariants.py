from harness.common import *
from app.engine.replay import digest

def run():
    rows=json.loads(sql("SELECT COALESCE(json_agg(json_build_object('id',q.id,'version',q.version,'total',q.total,'result',q.result,'hash',q.result_hash,'exists',r.version IS NOT NULL)), '[]'::json) FROM quotes q LEFT JOIN rule_sets r ON r.version=q.version"))
    assert rows,'No quotes to validate'
    for q in rows:
        r=q['result']; check(r); assert q['exists'] and q['version']==r['trace']['version'] and q['total']==r['total'] and digest(r)==q['hash']
    with httpx.Client(timeout=60) as c:
        for q in rows[::max(1,len(rows)//100)][:100]: assert request(c,'GET',f"/quotes/{q['id']}/replay")['match']
    print(f'{len(rows)} persisted quotes: allocation, version and hash invariants pass')
if __name__=='__main__': run()
