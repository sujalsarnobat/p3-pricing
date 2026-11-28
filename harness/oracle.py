"""Brute-force reference solver over the SAME candidate set and constraints as the engine.

Exhaustive include/exclude over every candidate app: only usable on small carts.
"""
from __future__ import annotations

from app.engine.candidates import all_candidates
from app.engine.model import condition_failure
from app.engine.order_layer import OrderLayer


def oracle_total(cart, ruleset, facts) -> int:
    units, gross = cart.units, cart.gross
    relevant = ruleset.relevant_rules({u.sku for u in units}, {u.category for u in units})
    item_rules, order_rules = [], []
    for r in relevant:
        if condition_failure(r, facts):
            continue
        if r.once_days is not None and r.id in facts.blocked_offers:
            continue
        (order_rules if r.layer == "order" else item_rules).append(r)
    apps = all_candidates(item_rules, units)
    max_uses = {r.id: r.max_uses for r in item_rules}
    layer = OrderLayer(order_rules)
    best = 0

    def rec(i, mask, item, groups, counts):
        nonlocal best
        if i == len(apps):
            best = max(best, item + layer.evaluate(gross - item)[0])
            return
        rec(i + 1, mask, item, groups, counts)
        a = apps[i]
        if a.mask & mask:
            return
        if a.group is not None and groups.get(a.group, a.rule_id) != a.rule_id:
            return
        m = max_uses[a.rule_id]
        if m is not None and counts.get(a.rule_id, 0) >= m:
            return
        g2 = dict(groups)
        if a.group is not None:
            g2[a.group] = a.rule_id
        c2 = dict(counts)
        c2[a.rule_id] = c2.get(a.rule_id, 0) + 1
        rec(i + 1, mask | a.mask, item + a.saving, g2, c2)

    rec(0, 0, 0, {}, {})
    return gross - best
