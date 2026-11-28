"""Live harness helpers. Run from the repository root using python -m harness.NAME."""
import os
import json
import subprocess
import time
from contextlib import contextmanager
from uuid import uuid4
import httpx

URLS = (os.getenv('LIVE_API_URL','http://localhost:8081'), os.getenv('LIVE_API_URL_2','http://localhost:8082'))
LB = os.getenv('LIVE_LB_URL','http://localhost:8080')

def request(c, method, path, body=None, base=None):
    r=c.request(method,(base or URLS[0])+path,json=body)
    if not r.is_success:
        raise RuntimeError(f'{method} {path}: {r.status_code} {r.text}')
    return r.json()

def publish(c, version, wait=True):
    request(c,'POST',f'/rulesets/{version}/publish')
    if wait:
        deadline=time.monotonic()+15
        for base in URLS:
            while request(c,'GET','/readyz',base=base)['version']!=version:
                if time.monotonic()>deadline: raise RuntimeError('Snapshot refresh timeout')
                time.sleep(.05)

def install(c,rules,wait=True):
    version=request(c,'POST','/rulesets',{'rules':rules})['version']
    publish(c,version,wait)
    return version

@contextmanager
def session():
    with httpx.Client(timeout=60, limits=httpx.Limits(max_connections=64)) as c:
        old=request(c,'GET','/rulesets/current')['version']
        try: yield c
        finally: publish(c,old)

def body(lines=None,customer=None,branch='b4'):
    return {'customer_id':customer or str(uuid4()),'branch_id':branch,'lines':lines if lines is not None else [{'line_id':'l1','sku':'CAP','category':'accessories','unit_price':1000,'qty':1}]}

def sql(query):
    """Use the compose database without publishing its port to the host."""
    return subprocess.check_output(['docker','compose','exec','-T','postgres','psql','-X','-qAt','-v','ON_ERROR_STOP=1','-U','pricing','-d','pricing','-c',query],text=True).strip()

def check(r):
    assert sum(l['item_discount']+l['order_discount'] for l in r['lines'])==r['discount']
    assert sum(l['net'] for l in r['lines'])==r['total']==r['gross']-r['discount']
    assert all(l['net']==l['gross']-l['item_discount']-l['order_discount']>=0 for l in r['lines'])
