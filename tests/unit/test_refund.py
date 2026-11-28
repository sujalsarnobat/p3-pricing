import pytest
from app.engine.refund import line_refund
from app.engine.model import ValidationFailure


def line(qty=1, price=1000, item=0, order=334):
    return {'line_id':'l1','qty':qty,'gross':qty*price,'item_discount':item,
            'order_discount':order,'net':qty*price-item-order}


def test_whole_line_uses_stored_net():
    assert line_refund(line()) == {'line_id':'l1','qty':1,'refund':666}


def test_partial_remainders_go_to_last_units():
    l = line(qty=3, order=1000)
    assert [line_refund(l,k)['refund'] for k in (1,2,3)] == [666,1333,2000]


def test_combined_rounding_never_refunds_negative():
    l = line(qty=2, price=1, item=1, order=1)
    assert line_refund(l,1)['refund'] == line_refund(l,2)['refund'] == 0


@pytest.mark.parametrize('qty',[0,-1,4,True,1.5])
def test_invalid_quantity(qty):
    with pytest.raises(ValidationFailure):
        line_refund(line(qty=3),qty)
