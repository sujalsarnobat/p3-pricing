"""Deterministic normal and overlapping (dense) carts."""
import argparse
import json
import random
from harness.gen_ruleset import SKUS, CATEGORIES


def generate(seed=43, dense=False):
    rng = random.Random(seed)
    skus = [SKUS[i%6] for i in range(30)] if dense else rng.sample(SKUS,30)
    return [{'line_id':f'l{i:02}', 'sku':sku, 'category':CATEGORIES[SKUS.index(sku)%len(CATEGORIES)], 'unit_price':rng.randrange(1000,6001,100), 'qty':1} for i,sku in enumerate(skus)]

if __name__ == '__main__':
    p=argparse.ArgumentParser(); p.add_argument('--seed',type=int,default=43); p.add_argument('--dense',action='store_true'); a=p.parse_args()
    print(json.dumps({'customer_id':'benchmark','branch_id':'b4','lines':generate(a.seed,a.dense)},indent=2))
