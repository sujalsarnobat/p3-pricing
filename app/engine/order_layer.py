"""Order-level discounts (thresholds, nth-visit). Pure; discount is monotone in net."""
from __future__ import annotations

from app.engine.model import Rule
from app.engine.money import percent_of


class OrderLayer:
    """Evaluates order-level rules at a given net (subtotal after item discounts).

    Each rule's threshold is checked against that net, before order discounts.
    A per-instance cache keeps repeated evaluations during one search cheap.
    """

    def __init__(self, rules):
        self.rules: tuple[Rule, ...] = tuple(sorted(rules, key=lambda r: r.id))
        self._cache: dict[int, tuple] = {}

    def evaluate(self, net: int) -> tuple[int, tuple]:
        """-> (total_discount, ((rule_id, priority, saving), ...) sorted by rule id)."""
        hit = self._cache.get(net)
        if hit is not None:
            return hit
        kept: list[tuple[Rule, int]] = []
        best_in_group: dict[str, tuple[tuple, Rule, int]] = {}
        for r in self.rules:
            if net < r.min_spend:
                continue
            d = percent_of(net, r.bps) if r.bps is not None else min(r.amount, net)
            if d <= 0:
                continue
            if r.group is None:
                kept.append((r, d))
            else:
                k = (-d, -r.priority, r.id)           # max discount, then priority, then lower id
                cur = best_in_group.get(r.group)
                if cur is None or k < cur[0]:
                    best_in_group[r.group] = (k, r, d)
        kept.extend((r, d) for _, r, d in best_in_group.values())
        remaining = max(net, 0)                       # cap the sum at net
        applied = []
        for r, d in sorted(kept, key=lambda x: (-x[0].priority, x[0].id)):
            s = min(d, remaining)
            remaining -= s
            if s > 0:
                applied.append((r.id, r.priority, s))
        applied.sort()
        result = (sum(s for _, _, s in applied), tuple(applied))
        self._cache[net] = result
        return result


NO_ORDER = OrderLayer(())
