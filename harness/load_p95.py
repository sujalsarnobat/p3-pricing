"""Open-loop load benchmark. Run on a disposable live Compose stack.
Latency includes client scheduling/queue delay so overload cannot hide behind a slow sender.
"""
import argparse
import asyncio
import cProfile
import io
import math
import pstats
import statistics
import time
from collections import Counter
from pathlib import Path
from uuid import uuid4
import httpx
from harness.common import LB, session, install, check
from harness.gen_ruleset import generate as ruleset
from harness.gen_carts import generate as carts


def percentile(values, p):
    if not values: return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered)*p/100)-1)]


def summary(values):
    return ', '.join(f'p{p}={percentile(values,p):.3f} ms' for p in (50,95,99)) if values else 'no samples'


async def load(body, version, rate, seconds, max_connections=128):
    end_to_end, pricing, nodes, budgets = [], [], [], set()
    errors = Counter(); cache_status = Counter(); truncated = 0
    sem = asyncio.Semaphore(max_connections)
    count = round(rate*seconds)
    async with httpx.AsyncClient(timeout=15, limits=httpx.Limits(max_connections=max_connections, max_keepalive_connections=max_connections)) as client:
        # Warm both replicas via the load balancer, excluded from measurements.
        for _ in range(4):
            response = await client.post(LB+'/quotes',json=body)
            response.raise_for_status()
            assert response.json()['version']==version
        start = time.perf_counter()
        async def one(scheduled):
            nonlocal truncated
            try:
                async with asyncio.timeout(15):
                    async with sem:
                        response = await client.post(LB+'/quotes',json=body)
                        elapsed = (time.perf_counter()-scheduled)*1000
                    response.raise_for_status()
                    q=response.json(); r=q['result']; check(r)
                    assert q['version']==r['trace']['version']==version
                    pm=float(response.headers['X-Pricing-Ms'])
                    assert math.isfinite(pm) and pm>=0
                    search=r['trace']['search']; n=search['nodes']; tr=search['truncated']
                    budget=q['facts']['search_max_nodes']
                    end_to_end.append(elapsed); pricing.append(pm); nodes.append(n); budgets.add(budget)
                    truncated+=int(tr)
                    cache_status[response.headers.get('X-Pricing-Cache', 'UNREPORTED')]+=1
            except Exception as exc:
                errors[f'{type(exc).__name__}: {str(exc)[:180]}']+=1
        tasks=[]
        for i in range(count):
            due=start+i/rate
            delay=due-time.perf_counter()
            if delay>0: await asyncio.sleep(delay)
            tasks.append(asyncio.create_task(one(due)))
        await asyncio.gather(*tasks)
        duration=time.perf_counter()-start
    return {'end_to_end':end_to_end,'pricing':pricing,'nodes':nodes,'budgets':budgets,'errors':errors,'truncated':truncated,'cache_status':cache_status,'count':count,'duration':duration}


def profile(rules, lines, budget):
    from app.engine.compile import compile_rules
    from app.engine.model import build_cart,Facts
    from app.engine.price import price
    snap=compile_rules(rules,1); cart=build_cart(lines); facts=Facts(branch_id='b4')
    pr=cProfile.Profile(); pr.enable()
    for _ in range(10): price(cart,snap,facts,budget)
    pr.disable(); buf=io.StringIO(); pstats.Stats(pr,stream=buf).sort_stats('cumulative').print_stats(20)
    return buf.getvalue()


def main():
    p=argparse.ArgumentParser(); p.add_argument('--rate',type=int,default=200); p.add_argument('--seconds',type=int,default=30); p.add_argument('--dense',action='store_true'); a=p.parse_args()
    if a.rate<=0 or a.seconds<=0: p.error('rate and seconds must be positive')
    rules=ruleset(); lines=carts(dense=a.dense); body={'customer_id':str(uuid4()),'branch_id':'b4','lines':lines}
    report=Path(__file__).with_name('LOAD_REPORT.md')
    parts=['# Load benchmark',f'500 rules; 30 lines; {a.rate} requests/s for {a.seconds} s; dense={a.dense}; target p95 < 50 ms.']
    failed=True
    try:
        with session() as c:
            version=install(c,rules)
            result=asyncio.run(load(body,version,a.rate,a.seconds))
        e=result['end_to_end']; pr=result['pricing']; n=result['nodes']; errors=result['errors']; budgets=result['budgets']
        failed=bool(errors) or len(e)!=result['count'] or not e or percentile(e,95)>=50
        parts.extend([f'Ruleset version: {version}; observed search budgets: {sorted(budgets)}',f'Scheduled: {result["count"]}; successful: {len(e)}; errors: {sum(errors.values())}; elapsed: {result["duration"]:.3f} s; achieved throughput: {len(e)/result["duration"]:.2f} successful requests/s',f'End-to-end: {summary(e)}',f'Pricing-only: {summary(pr)}',f'Search nodes: min={min(n)}, mean={statistics.mean(n):.1f}, max={max(n)}' if n else 'Search nodes: no samples',f'Truncated: {result["truncated"]}/{len(e)} successful quotes',f'Pricing cache status: {dict(result["cache_status"])}',f'Errors: {dict(errors)}',f'Latency target: {"FAIL" if failed else "PASS"}'])
        if failed:
            parts.extend(['## Local pure-engine profile (not server wall-clock timing)','```text',profile(rules,lines,max(budgets,default=500)),'```','Next steps: inspect queueing, DB latency, CPU contention and truncation; tune budget only if golden and oracle checks remain green.'])
    except Exception as exc:
        failed=True; parts.append(f'Benchmark failed: {type(exc).__name__}: {exc}')
    report.write_text('\n\n'.join(parts)+'\n',encoding='utf-8'); print('\n'.join(parts),flush=True)
    return int(failed)

if __name__=='__main__': raise SystemExit(main())
