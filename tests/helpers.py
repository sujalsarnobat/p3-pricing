from app.engine.compile import compile_rules
from app.engine.model import Facts, build_cart
from app.engine.price import price

SHIRT = ("SHIRT", "apparel", 2000)
JEANS = ("JEANS", "apparel", 5000)
CAP = ("CAP", "accessories", 1000)
SOCKS = ("SOCKS", "accessories", 500)
T = {"shirt": {"skus": ["SHIRT"]}, "jeans": {"skus": ["JEANS"]}, "cap": {"skus": ["CAP"]},
     "socks": {"skus": ["SOCKS"]}, "apparel": {"categories": ["apparel"]},
     "acc": {"categories": ["accessories"]}, "any": {"any": True}}


def make_lines(*items):
    """items: item or (item, qty); one cart line per entry."""
    lines = []
    for i, it in enumerate(items):
        (sku, cat, p), qty = (it if isinstance(it[0], tuple) else (it, 1))
        lines.append({"line_id": f"l{i + 1}", "sku": sku, "category": cat, "unit_price": p, "qty": qty})
    return lines


def check_invariants(res):
    assert sum(l["item_discount"] + l["order_discount"] for l in res["lines"]) == res["discount"]
    assert res["gross"] - res["discount"] == res["total"]
    for l in res["lines"]:
        assert l["net"] == l["gross"] - l["item_discount"] - l["order_discount"] >= 0


def run(rules, *items, facts=None, max_nodes=20000, version=1, lines=None):
    rs = compile_rules(rules, version)
    cart = build_cart(lines if lines is not None else make_lines(*items))
    res = price(cart, rs, Facts.from_dict(facts), max_nodes)
    check_invariants(res)
    return res


def applied_ids(res):
    return [e["rule"] for e in res["trace"]["applied"]]


def rejected(res):
    return {e["rule"]: e["reason"] for e in res["trace"]["rejected"]}
