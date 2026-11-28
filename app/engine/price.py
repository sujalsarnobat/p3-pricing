"""The pure pricing entrypoint: price(cart, ruleset, facts) -> result dict.

No DB, no clock, no randomness. Everything it needs arrives as arguments.
"""
from __future__ import annotations

from app.engine.candidates import all_candidates
from app.engine.compile import CompiledRuleSet
from app.engine.model import Cart, Facts, condition_failure
from app.engine.money import spread
from app.engine.order_layer import OrderLayer
from app.engine.search import search
from app.engine.trace import build_applied, build_rejected

DEFAULT_MAX_NODES = 20000


def price(cart: Cart, ruleset: CompiledRuleSet, facts: Facts, max_nodes: int = DEFAULT_MAX_NODES) -> dict:
    units = cart.units
    gross = cart.gross
    relevant = ruleset.relevant_rules({u.sku for u in units}, {u.category for u in units})

    inactive: dict[str, str] = {}
    item_rules, order_rules = [], []
    for r in relevant:
        failed = condition_failure(r, facts)
        if failed:
            inactive[r.id] = f"condition_failed:{failed}"
        elif r.once_days is not None and r.id in facts.blocked_offers:
            inactive[r.id] = "once_per_30_days_claimed"
        elif r.layer == "order":
            order_rules.append(r)
        else:
            item_rules.append(r)

    apps = all_candidates(item_rules, units)
    out = search(apps, {r.id: r for r in item_rules}, OrderLayer(order_rules), gross, max_nodes)

    # Allocate: item discounts per line, then the order discount spread over line nets.
    item_disc = [0] * len(cart.lines)
    for a in out.chosen:
        for ui, s in zip(a.unit_indices, a.unit_savings):
            item_disc[units[ui].line_idx] += s
    line_gross = [ln.unit_price * ln.qty for ln in cart.lines]
    net_items = [g - d for g, d in zip(line_gross, item_disc)]
    order_disc = spread(out.order_discount, net_items)

    lines = []
    for ln, g, idisc, odisc in zip(cart.lines, line_gross, item_disc, order_disc):
        lines.append({"line_id": ln.line_id, "sku": ln.sku, "qty": ln.qty, "gross": g,
                      "item_discount": idisc, "order_discount": odisc, "net": g - idisc - odisc})
    discount = out.item_saving + out.order_discount
    total = gross - discount
    assert sum(ln["item_discount"] + ln["order_discount"] for ln in lines) == discount
    assert all(ln["net"] >= 0 for ln in lines) and total == sum(ln["net"] for ln in lines)

    applied = build_applied(out.chosen, out.order_applied, units)
    applied_ids = {e["rule"] for e in applied}
    rules_by_id = {r.id: r for r in relevant}
    group_winner = {rules_by_id[i].group: i for i in applied_ids if rules_by_id[i].group is not None}
    rejected = build_rejected(relevant, inactive, applied_ids, {a.rule_id for a in apps},
                              group_winner, gross - out.item_saving)
    return {
        "total": total,
        "gross": gross,
        "discount": discount,
        "lines": lines,
        "trace": {
            "version": ruleset.version,
            "applied": applied,
            "rejected": rejected,
            "search": {"nodes": out.nodes, "truncated": out.truncated, "components": out.components},
        },
    }
