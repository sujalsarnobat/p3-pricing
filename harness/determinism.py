from concurrent.futures import ThreadPoolExecutor
from harness.common import *

def run():
    with session() as c:
        v=install(c,[{'id':'P','type':'percent_off','target':{'any':True},'percent':17}]); b=body()
        def one(i):
            q=request(c,'POST','/quotes',b,base=URLS[i%2]); check(q['result']); assert q['version']==v; return q['result_hash']
        with ThreadPoolExecutor(max_workers=16) as ex: hashes=list(ex.map(one,range(1000)))
        assert len(set(hashes))==1
    print('1000 quotes across two replicas: identical hashes')
if __name__=='__main__': run()
