"""Money helpers. All money is integer minor units; never a float."""
from decimal import Decimal, InvalidOperation


def to_bps(percent) -> int:
    """Percent (int, str or Decimal, at most 2 decimals) -> integer basis points.

    40 -> 4000, "12.5" -> 1250. Rejects floats, bools, >2 decimals, outside 0..100.
    """
    if isinstance(percent, bool) or not isinstance(percent, (int, str, Decimal)):
        raise ValueError("percent must be an int, str or Decimal")
    try:
        d = Decimal(percent)
    except InvalidOperation:
        raise ValueError(f"invalid percent: {percent!r}")
    if not d.is_finite():
        raise ValueError(f"invalid percent: {percent!r}")
    if d.normalize().as_tuple().exponent < -2:
        raise ValueError("percent has more than 2 decimals")
    if d < 0 or d > 100:
        raise ValueError("percent must be between 0 and 100")
    return int(d * 100)


def percent_of(amount: int, bps: int) -> int:
    """amount * bps / 10000, rounded half-up, integers only."""
    return (amount * bps + 5000) // 10000


def spread(total: int, weights: list[int]) -> list[int]:
    """Split `total` over `weights` exactly (largest remainder).

    Sum of result == total (when sum(weights) > 0). Remainder ties go to the LAST index,
    so spread(1000, [1000, 1000, 1000]) == [333, 333, 334].
    """
    if total < 0 or any(w < 0 for w in weights):
        raise ValueError("total and weights must be non-negative")
    w_sum = sum(weights)
    if total == 0 or w_sum == 0:
        return [0] * len(weights)
    base = [total * w // w_sum for w in weights]
    rem = [total * w % w_sum for w in weights]
    extra = total - sum(base)
    order = sorted(range(len(weights)), key=lambda i: (rem[i], i), reverse=True)
    for i in order[:extra]:
        base[i] += 1
    return base
