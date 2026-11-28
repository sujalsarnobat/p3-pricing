from concurrent.futures import ThreadPoolExecutor
from threading import Event, Barrier
from harness.common import *

def run():
    with session() as c:
        def rules(tag,p): return [{'id':tag+'-P','type':'percent_off','target':{'any':True},'percent':p},{'id':tag+'-Q','type':'fixed_off','target':{'any':True},'amount':1}]
        a=install(c,rules('a',10)); b=request(c,'POST','/rulesets',{'rules':rules('b',20)})['version']; payload=body(); gate=Barrier(9); ready=Event()
        def worker(i):
            rows=[]
            for _ in range(30): rows.append(request(c,'POST','/quotes',payload,base=URLS[i%2]))
            gate.wait(timeout=90)
            for _ in range(30): rows.append(request(c,'POST','/quotes',payload,base=URLS[i%2]))
            if not ready.wait(90): raise RuntimeError('Publish did not finish')
            rows.append(request(c,'POST','/quotes',payload,base=URLS[i%2])); return rows
        with ThreadPoolExecutor(max_workers=8) as ex:
            futures=[ex.submit(worker,i) for i in range(8)]
            gate.wait(timeout=90)
            try: publish(c,b)
            finally: ready.set()
            rows=[q for f in futures for q in f.result()]
        for q in rows:
            v=q['version']; tag={a:'a-',b:'b-'}[v]; r=q['result']; check(r)
            assert r['trace']['version']==v and r['total']=={a:900,b:800}[v]
            assert all(x['rule'].startswith(tag) for k in ('applied','rejected') for x in r['trace'][k])
        old=[q for q in rows if q['version']==a]; assert len(old)>=200 and any(q['version']==b for q in rows)
        for i,q in enumerate(old[:200]):
            replay=request(c,'GET',f"/quotes/{q['id']}/replay",base=URLS[i%2]); assert replay['match'] and replay['replay']==q['result']
    print(f'{len(rows)} quotes: no mixed versions; 200 historical replays match')
if __name__=='__main__': run()
