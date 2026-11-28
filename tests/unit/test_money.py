import pytest
from decimal import Decimal

from app.engine.money import percent_of, spread, to_bps


def test_spec_example():
    assert spread(1000, [1000, 1000, 1000]) == [333, 333, 334]


def test_spread_weighted_by_hand():
    # 1000 over 100/200/700 -> exact 100/200/700
    assert spread(1000, [100, 200, 700]) == [100, 200, 700]
    # 10 over 1/1/1 -> 3,3,4 (tie -> last)
    assert spread(10, [1, 1, 1]) == [3, 3, 4]
    # 5 over 3/1 -> 3.75/1.25 -> 4/1
    assert spread(5, [3, 1]) == [4, 1]


def test_spread_edges():
    assert spread(0, [5, 5]) == [0, 0]
    assert spread(100, [0, 0]) == [0, 0]
    assert spread(100, []) == []
    assert spread(77, [9]) == [77]
    assert spread(100, [0, 50, 0]) == [0, 100, 0]
    big = 10**15
    assert sum(spread(big + 7, [3, 5, 11])) == big + 7


def test_spread_rejects_negative():
    with pytest.raises(ValueError):
        spread(-1, [1])
    with pytest.raises(ValueError):
        spread(1, [-1, 2])


def test_to_bps():
    assert to_bps(40) == 4000
    assert to_bps("12.5") == 1250
    assert to_bps("12.50") == 1250
    assert to_bps("0.01") == 1
    assert to_bps(Decimal("100")) == 10000
    assert to_bps(0) == 0


@pytest.mark.parametrize("bad", [12.5, "12.505", "abc", -1, 101, "101", True, None, "NaN"])
def test_to_bps_rejects(bad):
    with pytest.raises(ValueError):
        to_bps(bad)


def test_percent_half_up():
    assert percent_of(2000, 4000) == 800      # 40% of 2000
    assert percent_of(5, 5000) == 3           # 2.5 -> 3 (half up)
    assert percent_of(5, 4999) == 2           # 2.4995 -> 2
    assert percent_of(1, 5000) == 1           # 0.5 -> 1
    assert percent_of(5000, 500) == 250
