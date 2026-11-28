import json
from decimal import Decimal
import pytest
from app.api.exact_json import parse_object, json_compatible
from app.engine.compile import compile_rules
from app.engine.model import build_cart, Facts, ValidationFailure
from app.engine.price import price


def test_numeric_decimal_percent_prices_and_survives_storage():
    body = parse_object(b'{"rules":[{"id":"P","type":"percent_off","target":{"any":true},"percent":12.5}]}')
    assert body['rules'][0]['percent'] == Decimal('12.5')
    raw = body['rules']
    snap = compile_rules(raw, 1)
    persisted = json.loads(json.dumps(json_compatible(raw)))
    assert persisted[0]['percent'] == '12.5'
    cart = build_cart([{'line_id':'l1','sku':'SHIRT','category':'apparel','unit_price':2000,'qty':1}])
    assert price(cart, snap, Facts(branch_id='b4'))['total'] == 1750
    assert price(cart, compile_rules(persisted, 1), Facts(branch_id='b4'))['total'] == 1750


@pytest.mark.parametrize('rule', [
    b'{"id":"P","type":"fixed_off","target":{"any":true},"amount":10.5}',
    b'{"id":1.5,"type":"percent_off","target":{"any":true},"percent":12.5}',
    b'{"id":"P","type":"percent_off","target":{"skus":[1.5]},"percent":12.5}',
    b'{"id":"P","type":"percent_off","target":{"any":true},"percent":12.555}',
    b'{"id":"P","type":"percent_off","target":{"any":true},"priority":1.5,"percent":12.5}',
])
def test_invalid_raw_types_rejected_before_normalization(rule):
    with pytest.raises(ValidationFailure):
        compile_rules(parse_object(b'{"rules":['+rule+b']}')['rules'], 0)


@pytest.mark.parametrize('raw', [b'{', b'[]', b'{"percent":NaN}', b'{"percent":Infinity}'])
def test_invalid_body(raw):
    with pytest.raises(ValidationFailure):
        parse_object(raw)
