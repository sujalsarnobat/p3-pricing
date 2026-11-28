from app.engine.compile import compile_rules
from app.engine.order_layer import OrderLayer


def layer(*raw):
    return OrderLayer(compile_rules(list(raw), 1).rules)


def ot(id, min_spend=0, **kw):
    return {"id": id, "type": "order_threshold", "min_spend": min_spend, **kw}


def test_threshold_boundary():
    l = layer(ot("t", 10000, amount=500))
    assert l.evaluate(9999)[0] == 0
    assert l.evaluate(10000)[0] == 500


def test_percent_half_up_and_fixed_capped():
    assert layer(ot("p", percent=50)).evaluate(5)[0] == 3
    assert layer(ot("f", amount=800)).evaluate(500)[0] == 500


def test_group_keeps_best_then_priority_then_id():
    l = layer(ot("a", percent=10, group="g"), ot("b", percent=20, group="g"))
    assert l.evaluate(1000) == (200, (("b", 0, 200),))
    l = layer(ot("a", amount=100, group="g", priority=1), ot("b", amount=100, group="g", priority=2))
    assert l.evaluate(1000)[1][0][0] == "b"
    l = layer(ot("b", amount=100, group="g"), ot("a", amount=100, group="g"))
    assert l.evaluate(1000)[1][0][0] == "a"


def test_ungrouped_stack_and_cap_at_net():
    l = layer(ot("a", amount=600), ot("b", amount=600))
    total, applied = l.evaluate(1000)
    assert total == 1000 and sum(s for _, _, s in applied) == 1000
    assert layer(ot("a", percent=10), ot("b", amount=50)).evaluate(1000)[0] == 150


def test_zero_discount_not_applied():
    assert layer(ot("a", percent=0)).evaluate(1000) == (0, ())
    assert layer().evaluate(1000) == (0, ())


def test_monotone_in_net():
    l = layer(ot("a", 500, percent=10), ot("b", 2000, amount=300, group="g"), ot("c", 100, percent=5, group="g"))
    vals = [l.evaluate(n)[0] for n in range(0, 5000, 7)]
    assert vals == sorted(vals)
