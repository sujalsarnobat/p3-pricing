"""Seeded, reproducible mixed promotion workload (no floating-point money)."""
import argparse
import json
import random

SKUS = tuple(f'SKU{i:02}' for i in range(60))
CATEGORIES = tuple(f'cat{i}' for i in range(8))

def generate(seed=42, count=500, version_tag=None):
    rng = random.Random(seed)
    rules = []
    for i in range(count):
        sku = rng.choice(SKUS)
        other = rng.choice([s for s in SKUS if s != sku])
        target = {'skus': [sku]} if i % 10 else {'categories': [rng.choice(CATEGORIES)]}
        rid = f'{version_tag}-r{i:04}' if version_tag else f'r{i:04}'
        kind = rng.choices(['percent_off','fixed_off','bogo','bundle','order_threshold'], [55,29,7,7,2])[0]
        r = {'id': rid, 'type': kind, 'priority': rng.randrange(5)}
        if kind == 'percent_off': r.update(target=target, percent=rng.randint(5,45))
        elif kind == 'fixed_off': r.update(target=target, amount=rng.randint(100,900))
        elif kind == 'bogo': r.update(buy={'target':{'skus':[sku]},'qty':2}, get={'target':{'skus':[other]},'qty':1})
        elif kind == 'bundle': r.update(components=[{'target':{'skus':[sku]},'qty':1},{'target':{'skus':[other]},'qty':1}],price=rng.randint(2500,6000))
        else: r.update(min_spend=rng.randint(30000,110000),percent=rng.randint(1,8),group=f'order-{i%3}')
        if kind != 'order_threshold' and i % 13 == 0: r['group'] = f'item-{i%7}'
        if i % 17 == 0: r['limits'] = {'once_per_customer_days':30}
        if i % 19 == 0: r['conditions'] = {'nth_visit':{'n':3,'mode':'eq'}}
        rules.append(r)
    return rules

if __name__ == '__main__':
    p=argparse.ArgumentParser(); p.add_argument('--seed',type=int,default=42); p.add_argument('--count',type=int,default=500); p.add_argument('--version-tag',choices=['a','b']); a=p.parse_args()
    print(json.dumps({'rules':generate(a.seed,a.count,a.version_tag)},indent=2))
