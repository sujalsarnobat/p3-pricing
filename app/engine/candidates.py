"""Rule -> candidate applications (Apps) over cart units. Pure, deterministic."""
from __future__ import annotations

from typing import Iterable

from app.engine.model import App, Rule, Target, Unit
from app.engine.money import percent_of, spread


def _make_app(rule: Rule, savings: dict[int, int]) -> App | None:
    """savings: unit index -> saving on that unit (0 for units that only 'participate')."""
    idx = tuple(sorted(savings))
    per_unit = tuple(savings[i] for i in idx)
    total = sum(per_unit)
    if total <= 0:
        return None
    mask = 0
    for i in idx:
        mask |= 1 << i
    return App(rule.id, rule.priority, rule.group, idx, mask, total, per_unit)


def _matching(units: Iterable[Unit], target: Target) -> list[Unit]:
    return [u for u in units if target.matches(u.sku, u.category)]


def _by_price_desc(units: Iterable[Unit]) -> list[Unit]:
    return sorted(units, key=lambda u: (-u.price, u.index))


def _by_price_asc(units: Iterable[Unit]) -> list[Unit]:
    return sorted(units, key=lambda u: (u.price, u.index))


def _percent_off(rule: Rule, units) -> list[App]:
    apps = (_make_app(rule, {u.index: percent_of(u.price, rule.bps)}) for u in _matching(units, rule.target))
    return [a for a in apps if a]


def _fixed_off(rule: Rule, units) -> list[App]:
    apps = (_make_app(rule, {u.index: min(rule.amount, u.price)}) for u in _matching(units, rule.target))
    return [a for a in apps if a]


def _bogo(rule: Rule, units) -> list[App]:
    bq, gq = rule.buy.qty, rule.get.qty
    out: list[App] = []
    if rule.buy.target == rule.get.target:
        pool = _by_price_desc(_matching(units, rule.buy.target))
        size = bq + gq
        for k in range(len(pool) // size):
            chunk = pool[k * size:(k + 1) * size]
            free = {u.index for u in chunk[bq:]}               # last gq = cheapest of the chunk
            app = _make_app(rule, {u.index: (u.price if u.index in free else 0) for u in chunk})
            if app:
                out.append(app)
        return out
    buy_pool = _by_price_desc(_matching(units, rule.buy.target))
    in_buy = {u.index for u in buy_pool}
    get_pool = _by_price_asc(u for u in _matching(units, rule.get.target) if u.index not in in_buy)
    for k in range(min(len(buy_pool) // bq, len(get_pool) // gq)):
        savings = {u.index: 0 for u in buy_pool[k * bq:(k + 1) * bq]}
        savings.update({u.index: u.price for u in get_pool[k * gq:(k + 1) * gq]})
        app = _make_app(rule, savings)
        if app:
            out.append(app)
    return out


def _bundle(rule: Rule, units) -> list[App]:
    pools: list[list[Unit]] = []
    claimed: set[int] = set()
    for comp in rule.components:                   # listed order; earlier pools are not reused
        pool = _by_price_desc(u for u in _matching(units, comp.target) if u.index not in claimed)
        claimed |= {u.index for u in pool}
        pools.append(pool)
    n_apps = min(len(p) // c.qty for p, c in zip(pools, rule.components))
    out: list[App] = []
    for k in range(n_apps):
        chosen: list[Unit] = []
        for pool, comp in zip(pools, rule.components):
            chosen.extend(pool[k * comp.qty:(k + 1) * comp.qty])
        chosen.sort(key=lambda u: u.index)
        saving = sum(u.price for u in chosen) - rule.price
        if saving <= 0:
            continue
        shares = spread(saving, [u.price for u in chosen])
        app = _make_app(rule, {u.index: s for u, s in zip(chosen, shares)})
        if app:
            out.append(app)
    return out


_BUILDERS = {"percent_off": _percent_off, "fixed_off": _fixed_off, "bogo": _bogo, "bundle": _bundle}


def candidates_for_rule(rule: Rule, units) -> list[App]:
    """All candidate applications of one item-level rule (order rules have none)."""
    builder = _BUILDERS.get(rule.type)
    return builder(rule, units) if builder else []


def all_candidates(rules: Iterable[Rule], units) -> list[App]:
    """Candidates of every item-level rule, in the global order (App.key)."""
    apps: list[App] = []
    for r in rules:
        apps.extend(candidates_for_rule(r, units))
    apps.sort(key=lambda a: a.key)
    return apps
