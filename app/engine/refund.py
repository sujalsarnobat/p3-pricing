"""Refund estimates based only on the original persisted line allocation."""
from app.engine.money import spread
from app.engine.model import ValidationFailure


def line_refund(line: dict, qty: int | None = None) -> dict:
    available = line['qty']
    qty = available if qty is None else qty
    if type(qty) is not int or not 1 <= qty <= available:
        raise ValidationFailure([f'qty: must be an integer between 1 and {available}'])
    if qty == available:
        amount = line['net']
    else:
        # Allocate combined discount once: independent rounding of both discounts
        # could exceed the price of a unit. Later units receive remainder pennies.
        unit_price = line['gross'] // available
        discounts = spread(line['item_discount'] + line['order_discount'], [1] * available)
        amount = qty * unit_price - sum(discounts[-qty:])
    return {'line_id': line['line_id'], 'qty': qty, 'refund': amount}
