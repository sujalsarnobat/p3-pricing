from hypothesis import given, strategies as st

from app.engine.money import spread

weights = st.lists(st.integers(min_value=0, max_value=10**9), min_size=1, max_size=30)
totals = st.integers(min_value=0, max_value=10**12)


@given(totals, weights)
def test_sum_is_exact(total, w):
    out = spread(total, w)
    assert len(out) == len(w)
    assert sum(out) == (total if sum(w) > 0 else 0)


@given(totals, weights)
def test_shares_bounded(total, w):
    out = spread(total, w)
    W = sum(w)
    for share, wi in zip(out, w):
        assert share >= 0
        if W > 0:
            assert share <= -(-total * wi // W)  # ceil(total*w/W)
        if wi == 0:
            assert share == 0


@given(totals, weights)
def test_deterministic(total, w):
    assert spread(total, w) == spread(total, list(w))
