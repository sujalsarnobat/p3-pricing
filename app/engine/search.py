"""Best-price selection: branch-and-bound set packing with a node budget. Pure, deterministic."""
from __future__ import annotations

import sys
from bisect import bisect_left
from dataclasses import dataclass

from app.engine.model import App
from app.engine.order_layer import NO_ORDER, OrderLayer

sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))   # DFS depth = number of apps


@dataclass(frozen=True)
class SearchOutcome:
    chosen: tuple[App, ...]
    item_saving: int
    order_discount: int
    order_applied: tuple          # ((rule_id, priority, saving), ...)
    nodes: int
    truncated: bool
    components: int


def _components(apps: list[App], rules) -> list[list[App]]:
    """Group apps that can interact: they share a unit, an exclusivity group, or a max-uses rule."""
    parent: dict = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for a in apps:
        anchor = ("u", a.unit_indices[0])
        find(anchor)
        for u in a.unit_indices[1:]:
            union(anchor, ("u", u))
        if a.group is not None:
            union(anchor, ("g", a.group))
        if rules[a.rule_id].max_uses is not None:
            union(anchor, ("r", a.rule_id))
    comps: dict = {}
    for a in apps:                                   # apps keep global order inside each component
        comps.setdefault(find(("u", a.unit_indices[0])), []).append(a)
    return list(comps.values())


def _solve(apps: list[App], rules, layer: OrderLayer, gross: int, budget: int):
    """Branch-and-bound over `apps` (already in global key order).

    Returns (chosen tuple, item_saving, nodes, truncated).
    Objective: item_saving + layer discount at net = gross - item_saving.
    """
    n = len(apps)
    dens = [-(-a.saving // len(a.unit_indices)) for a in apps]       # ceil(saving / units)
    idxs: dict[int, list[int]] = {}
    for i, a in enumerate(apps):
        for u in a.unit_indices:
            idxs.setdefault(u, []).append(i)
    unit_info = []
    for u in sorted(idxs):
        lst = idxs[u]
        suffix_max = [dens[i] for i in lst]
        for k in range(len(suffix_max) - 2, -1, -1):
            if suffix_max[k + 1] > suffix_max[k]:
                suffix_max[k] = suffix_max[k + 1]
        unit_info.append((1 << u, lst, suffix_max))
    max_uses = [rules[a.rule_id].max_uses for a in apps]

    group_rule: dict[str, str] = {}
    counts: dict[str, int] = {}

    def feasible(i: int, mask: int) -> bool:
        a = apps[i]
        if a.mask & mask:
            return False
        if a.group is not None and group_rule.get(a.group, a.rule_id) != a.rule_id:
            return False
        m = max_uses[i]
        return m is None or counts.get(a.rule_id, 0) < m

    best_total, best_key, best_chosen = -1, None, ()

    def consider(chosen, item):
        nonlocal best_total, best_key, best_chosen
        od, applied = layer.evaluate(gross - item)
        total = item + od
        if total < best_total:
            return
        key = sorted([(-a.priority, a.rule_id, a.unit_indices) for a in chosen]
                     + [(-p, rid, ()) for rid, p, _ in applied])
        if total > best_total or key < best_key:
            best_total, best_key, best_chosen = total, key, tuple(chosen)

    # Incumbents: the empty selection and the greedy one (a safe answer if the budget runs out).
    consider([], 0)
    g_chosen, g_mask, g_item = [], 0, 0
    for i, a in enumerate(apps):
        if feasible(i, g_mask):
            g_chosen.append(a)
            g_mask |= a.mask
            g_item += a.saving
            if a.group is not None:
                group_rule[a.group] = a.rule_id
            counts[a.rule_id] = counts.get(a.rule_id, 0) + 1
    consider(g_chosen, g_item)
    group_rule.clear()
    counts.clear()

    nodes = 0
    truncated = False

    def dfs(i, mask, item, chosen):
        nonlocal nodes, truncated
        if truncated:
            return
        nodes += 1
        if nodes > budget:
            truncated = True
            return
        while i < n and not feasible(i, mask):
            i += 1
        if i == n:
            consider(chosen, item)
            return
        # Upper bound: what is saved so far + best possible density on the still-free units
        # (using only apps from i on) + the order discount at the current net (monotone in net).
        ub = item + layer.evaluate(gross - item)[0]
        for bit, lst, suffix_max in unit_info:
            if mask & bit:
                continue
            pos = bisect_left(lst, i)
            if pos < len(lst):
                ub += suffix_max[pos]
        if ub < best_total:                      # strict <: equal-total alternatives still get explored
            return
        a = apps[i]
        old = group_rule.get(a.group) if a.group is not None else None
        if a.group is not None:
            group_rule[a.group] = a.rule_id
        counts[a.rule_id] = counts.get(a.rule_id, 0) + 1
        chosen.append(a)
        dfs(i + 1, mask | a.mask, item + a.saving, chosen)
        chosen.pop()
        counts[a.rule_id] -= 1
        if a.group is not None:
            if old is None:
                del group_rule[a.group]
            else:
                group_rule[a.group] = old
        dfs(i + 1, mask, item, chosen)

    dfs(0, 0, 0, [])
    return best_chosen, sum(a.saving for a in best_chosen), nodes, truncated


def search(apps: list[App], rules, layer: OrderLayer, gross: int, max_nodes: int) -> SearchOutcome:
    """apps: candidates in global order. rules: rule_id -> Rule for the apps' rules."""
    if layer.evaluate(gross)[0] == 0:
        # No order-level discount can ever apply (monotone in net), so components are independent.
        comps = _components(apps, rules)
        chosen: list[App] = []
        nodes, truncated = 0, False
        for comp in comps:
            ch, _, nd, tr = _solve(comp, rules, NO_ORDER, 0, max_nodes - nodes)
            chosen.extend(ch)
            nodes += nd
            truncated = truncated or tr
        item = sum(a.saving for a in chosen)
        n_comps = len(comps)
        od, applied = 0, ()
    else:
        ch, item, nodes, truncated = _solve(apps, rules, layer, gross, max_nodes)
        chosen = list(ch)
        n_comps = 1
        od, applied = layer.evaluate(gross - item)
    chosen.sort(key=lambda a: a.key)
    return SearchOutcome(tuple(chosen), item, od, applied, nodes, truncated, n_comps)
