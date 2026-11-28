"""Plain immutable data types for the pure engine. No I/O."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal  # noqa: F401  (rules may carry Decimal percents before compile)

RULE_TYPES = ("percent_off", "fixed_off", "bogo", "bundle", "order_threshold")
ORDER_LAYER_TYPES = ("order_threshold",)
MAX_LINES = 100
MAX_UNITS = 500


class ValidationFailure(Exception):
    """Carries ALL validation errors (rules or cart), not just the first."""

    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


@dataclass(frozen=True)
class Target:
    skus: frozenset = frozenset()
    categories: frozenset = frozenset()
    anything: bool = False

    def matches(self, sku: str, category: str) -> bool:
        return self.anything or sku in self.skus or category in self.categories


@dataclass(frozen=True)
class Slot:
    """A target plus a quantity (bogo buy/get, bundle component)."""
    target: Target
    qty: int


@dataclass(frozen=True)
class Rule:
    id: str
    type: str
    priority: int = 0
    group: str | None = None
    max_uses: int | None = None
    nth_visit: tuple[int, str] | None = None      # (n, "eq" | "every")
    branch_in: frozenset | None = None
    once_days: int | None = None                  # limits.once_per_customer_days
    target: Target | None = None                  # percent_off, fixed_off
    bps: int | None = None                        # percent_off, order_threshold
    amount: int | None = None                     # fixed_off, order_threshold
    buy: Slot | None = None                       # bogo
    get: Slot | None = None                       # bogo
    components: tuple[Slot, ...] = ()             # bundle
    price: int | None = None                      # bundle
    min_spend: int | None = None                  # order_threshold

    @property
    def layer(self) -> str:
        return "order" if self.type in ORDER_LAYER_TYPES else "item"


@dataclass(frozen=True)
class Facts:
    """Per-customer facts, supplied as plain data so pricing stays pure."""
    visit_number: int = 1
    branch_id: str = ""
    blocked_offers: frozenset = frozenset()
    month: str = ""

    @staticmethod
    def from_dict(d: dict | None) -> "Facts":
        d = d or {}
        return Facts(
            visit_number=int(d.get("visit_number", 1)),
            branch_id=str(d.get("branch_id", "")),
            blocked_offers=frozenset(d.get("blocked_offers", ())),
            month=str(d.get("month", "")),
        )

    def to_dict(self) -> dict:
        return {
            "visit_number": self.visit_number,
            "branch_id": self.branch_id,
            "blocked_offers": sorted(self.blocked_offers),
            "month": self.month,
        }


def condition_failure(rule: Rule, facts: Facts) -> str | None:
    """None if the rule's conditions pass, else 'nth_visit' or 'branch'."""
    if rule.nth_visit is not None:
        n, mode = rule.nth_visit
        ok = facts.visit_number == n if mode == "eq" else facts.visit_number % n == 0
        if not ok:
            return "nth_visit"
    if rule.branch_in is not None and facts.branch_id not in rule.branch_in:
        return "branch"
    return None


@dataclass(frozen=True)
class Line:
    line_id: str
    sku: str
    category: str
    unit_price: int
    qty: int


@dataclass(frozen=True)
class Unit:
    index: int       # global, in line order
    line_idx: int
    sku: str
    category: str
    price: int
    uid: str         # f"{sku}#{n}", n counts per sku from 1 across lines


@dataclass(frozen=True)
class Cart:
    lines: tuple[Line, ...]
    units: tuple[Unit, ...] = field(default=())

    @property
    def gross(self) -> int:
        return sum(u.price for u in self.units)


@dataclass(frozen=True)
class App:
    """One way a rule can apply: a set of units and the saving it produces."""
    rule_id: str
    priority: int
    group: str | None
    unit_indices: tuple[int, ...]      # ascending
    mask: int                          # bitmask over unit indices
    saving: int
    unit_savings: tuple[int, ...]      # aligned with unit_indices, sums to saving

    @property
    def key(self) -> tuple:
        """Global candidate order: biggest saving, then priority, then rule id, then units."""
        return (-self.saving, -self.priority, self.rule_id, self.unit_indices)


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def build_cart(raw_lines) -> Cart:
    """Validate raw cart lines and expand them into units (spec 5.1)."""
    errs: list[str] = []
    if not isinstance(raw_lines, list) or not raw_lines:
        raise ValidationFailure(["lines: must be a non-empty list"])
    if len(raw_lines) > MAX_LINES:
        raise ValidationFailure([f"lines: at most {MAX_LINES} lines"])
    lines: list[Line] = []
    seen: set[str] = set()
    total_qty = 0
    for i, raw in enumerate(raw_lines):
        p = f"lines[{i}]"
        if not isinstance(raw, dict):
            errs.append(f"{p}: must be an object")
            continue
        ok = True
        for k in ("line_id", "sku", "category"):
            if not isinstance(raw.get(k), str) or not raw.get(k):
                errs.append(f"{p}.{k}: must be a non-empty string")
                ok = False
        price, qty = raw.get("unit_price"), raw.get("qty")
        if not _is_int(price) or price < 0:
            errs.append(f"{p}.unit_price: must be a non-negative integer (minor units)")
            ok = False
        if not _is_int(qty) or qty < 1:
            errs.append(f"{p}.qty: must be an integer >= 1")
            ok = False
        if not ok:
            continue
        if raw["line_id"] in seen:
            errs.append(f"{p}.line_id: duplicate {raw['line_id']!r}")
            continue
        seen.add(raw["line_id"])
        total_qty += qty
        lines.append(Line(raw["line_id"], raw["sku"], raw["category"], price, qty))
    if not errs and total_qty > MAX_UNITS:
        errs.append(f"cart: at most {MAX_UNITS} units")
    if errs:
        raise ValidationFailure(errs)

    units: list[Unit] = []
    per_sku: dict[str, int] = {}
    for li, line in enumerate(lines):
        for _ in range(line.qty):
            n = per_sku.get(line.sku, 0) + 1
            per_sku[line.sku] = n
            units.append(Unit(len(units), li, line.sku, line.category, line.unit_price, f"{line.sku}#{n}"))
    return Cart(tuple(lines), tuple(units))
