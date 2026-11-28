"""Validate raw rule JSON and compile it into an immutable, indexed CompiledRuleSet."""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Iterable, Mapping

from app.engine.model import RULE_TYPES, Rule, Slot, Target, ValidationFailure
from app.engine.money import to_bps


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _target(raw, path: str, errs: list[str]) -> Target | None:
    if not isinstance(raw, dict):
        errs.append(f"{path}: target must be an object")
        return None
    keys = [k for k in ("skus", "categories", "any") if k in raw]
    if len(keys) != 1:
        errs.append(f"{path}: target needs exactly one of skus, categories, any")
        return None
    k = keys[0]
    if k == "any":
        if raw["any"] is not True:
            errs.append(f"{path}.any: must be true")
            return None
        return Target(anything=True)
    v = raw[k]
    if not isinstance(v, list) or not v or not all(isinstance(x, str) and x for x in v):
        errs.append(f"{path}.{k}: must be a non-empty list of strings")
        return None
    return Target(skus=frozenset(v)) if k == "skus" else Target(categories=frozenset(v))


def _slot(raw, path: str, errs: list[str]) -> Slot | None:
    if not isinstance(raw, dict):
        errs.append(f"{path}: must be an object with target and qty")
        return None
    t = _target(raw.get("target"), f"{path}.target", errs)
    q = raw.get("qty")
    if not _is_int(q) or q < 1:
        errs.append(f"{path}.qty: must be an integer >= 1")
        return None
    return Slot(t, q) if t is not None else None


def _money(raw: dict, field: str, path: str, errs: list[str]) -> int | None:
    v = raw.get(field)
    if not _is_int(v) or v < 0:
        errs.append(f"{path}.{field}: must be a non-negative integer (minor units)")
        return None
    return v


def _percent(raw: dict, path: str, errs: list[str]) -> int | None:
    if "percent" not in raw:
        errs.append(f"{path}.percent: required")
        return None
    try:
        return to_bps(raw["percent"])
    except ValueError as e:
        errs.append(f"{path}.percent: {e}")
        return None


def _parse_conditions(raw, path: str, errs: list[str]):
    nth, branch = None, None
    if raw is None:
        return nth, branch
    if not isinstance(raw, dict):
        errs.append(f"{path}: must be an object")
        return nth, branch
    if raw.get("nth_visit") is not None:
        nv = raw["nth_visit"]
        if (not isinstance(nv, dict) or not _is_int(nv.get("n")) or nv["n"] < 1
                or nv.get("mode") not in ("eq", "every")):
            errs.append(f"{path}.nth_visit: needs n >= 1 and mode 'eq' or 'every'")
        else:
            nth = (nv["n"], nv["mode"])
    if raw.get("branch_in") is not None:
        b = raw["branch_in"]
        if not isinstance(b, list) or not b or not all(isinstance(x, str) and x for x in b):
            errs.append(f"{path}.branch_in: must be a non-empty list of strings")
        else:
            branch = frozenset(b)
    return nth, branch


def _parse_rule(raw, idx: int, errs: list[str]) -> Rule | None:
    start = len(errs)
    if not isinstance(raw, dict):
        errs.append(f"rules[{idx}]: must be an object")
        return None
    rid = raw.get("id")
    path = f"rules[{idx}]" + (f"({rid})" if isinstance(rid, str) else "")
    if not isinstance(rid, str) or not rid:
        errs.append(f"{path}.id: must be a non-empty string")
    rtype = raw.get("type")
    if rtype not in RULE_TYPES:
        errs.append(f"{path}.type: unknown type {rtype!r}")
        return None

    priority = raw.get("priority", 0)
    if not _is_int(priority):
        errs.append(f"{path}.priority: must be an integer")
    group = raw.get("group")
    if group is not None and (not isinstance(group, str) or not group):
        errs.append(f"{path}.group: must be null or a non-empty string")
    max_uses = raw.get("max_uses_per_order")
    if max_uses is not None and (not _is_int(max_uses) or max_uses < 1):
        errs.append(f"{path}.max_uses_per_order: must be null or an integer >= 1")
    nth, branch = _parse_conditions(raw.get("conditions"), f"{path}.conditions", errs)
    once = None
    limits = raw.get("limits")
    if limits is not None:
        if not isinstance(limits, dict):
            errs.append(f"{path}.limits: must be an object")
        elif limits.get("once_per_customer_days") is not None:
            d = limits["once_per_customer_days"]
            if not _is_int(d) or d < 1:
                errs.append(f"{path}.limits.once_per_customer_days: must be an integer >= 1")
            else:
                once = d

    extra: dict = {}
    if rtype == "percent_off":
        extra["target"] = _target(raw.get("target"), f"{path}.target", errs)
        extra["bps"] = _percent(raw, path, errs)
    elif rtype == "fixed_off":
        extra["target"] = _target(raw.get("target"), f"{path}.target", errs)
        extra["amount"] = _money(raw, "amount", path, errs)
    elif rtype == "bogo":
        extra["buy"] = _slot(raw.get("buy"), f"{path}.buy", errs)
        extra["get"] = _slot(raw.get("get"), f"{path}.get", errs)
    elif rtype == "bundle":
        comps = raw.get("components")
        if not isinstance(comps, list) or not comps:
            errs.append(f"{path}.components: must be a non-empty list")
        else:
            slots = [_slot(c, f"{path}.components[{i}]", errs) for i, c in enumerate(comps)]
            extra["components"] = tuple(s for s in slots if s is not None)
        extra["price"] = _money(raw, "price", path, errs)
    else:  # order_threshold
        extra["min_spend"] = _money(raw, "min_spend", path, errs)
        has_p, has_a = "percent" in raw, "amount" in raw
        if has_p == has_a:
            errs.append(f"{path}: order_threshold needs exactly one of percent or amount")
        elif has_p:
            extra["bps"] = _percent(raw, path, errs)
        else:
            extra["amount"] = _money(raw, "amount", path, errs)

    if len(errs) > start:
        return None
    return Rule(id=rid, type=rtype, priority=priority, group=group, max_uses=max_uses,
                nth_visit=nth, branch_in=branch, once_days=once, **extra)


def _targets_of(rule: Rule) -> Iterable[Target]:
    if rule.target is not None:
        yield rule.target
    if rule.buy is not None:
        yield rule.buy.target
    if rule.get is not None:
        yield rule.get.target
    for c in rule.components:
        yield c.target


@dataclass(frozen=True)
class CompiledRuleSet:
    """Immutable snapshot. A request reads one of these once and uses only it."""
    version: int
    rules: tuple[Rule, ...]                       # sorted by id
    by_sku: Mapping[str, tuple[Rule, ...]]
    by_category: Mapping[str, tuple[Rule, ...]]
    any_rules: tuple[Rule, ...]
    order_rules: tuple[Rule, ...]
    offer_ids: frozenset

    def relevant_rules(self, skus: Iterable[str], categories: Iterable[str]) -> tuple[Rule, ...]:
        """Rules the index surfaces for a cart (conditions are NOT filtered here),
        deduplicated and sorted by id."""
        found: dict[str, Rule] = {}
        for s in set(skus):
            for r in self.by_sku.get(s, ()):
                found[r.id] = r
        for c in set(categories):
            for r in self.by_category.get(c, ()):
                found[r.id] = r
        for r in self.any_rules + self.order_rules:
            found[r.id] = r
        return tuple(found[k] for k in sorted(found))


def compile_rules(raw_rules, version: int) -> CompiledRuleSet:
    """Validate (collecting all errors, raising ValidationFailure) then index."""
    if not isinstance(raw_rules, list):
        raise ValidationFailure(["rules: must be a list"])
    errs: list[str] = []
    parsed: list[Rule] = []
    seen: set[str] = set()
    for i, raw in enumerate(raw_rules):
        rule = _parse_rule(raw, i, errs)
        rid = raw.get("id") if isinstance(raw, dict) else None
        if isinstance(rid, str) and rid:
            if rid in seen:
                errs.append(f"rules[{i}]({rid}).id: duplicate id")
            seen.add(rid)
        if rule is not None:
            parsed.append(rule)

    layers: dict[str, set[str]] = {}
    for r in parsed:
        if r.group is not None:
            layers.setdefault(r.group, set()).add(r.layer)
    for g in sorted(layers):
        if len(layers[g]) > 1:
            errs.append(f"group {g!r}: spans item-level and order-level rules")
    if errs:
        raise ValidationFailure(errs)

    rules = tuple(sorted(parsed, key=lambda r: r.id))
    by_sku: dict[str, list[Rule]] = {}
    by_cat: dict[str, list[Rule]] = {}
    any_rules: list[Rule] = []
    order_rules: list[Rule] = []
    for r in rules:                      # already id-sorted, so every list is id-sorted
        if r.layer == "order":
            order_rules.append(r)
            continue
        targets = list(_targets_of(r))
        if any(t.anything for t in targets):
            any_rules.append(r)
            continue
        for t in targets:
            for s in t.skus:
                if r not in by_sku.setdefault(s, []):
                    by_sku[s].append(r)
            for c in t.categories:
                if r not in by_cat.setdefault(c, []):
                    by_cat[c].append(r)
    return CompiledRuleSet(
        version=version,
        rules=rules,
        by_sku=MappingProxyType({k: tuple(v) for k, v in by_sku.items()}),
        by_category=MappingProxyType({k: tuple(v) for k, v in by_cat.items()}),
        any_rules=tuple(any_rules),
        order_rules=tuple(order_rules),
        offer_ids=frozenset(r.id for r in rules if r.once_days is not None),
    )
