from time import perf_counter
from uuid import UUID
from fastapi import APIRouter, Body, Response, HTTPException
from app.config import SEARCH_MAX_NODES
from app.engine.model import build_cart, ValidationFailure
from app.engine.price import price
from app.engine.replay import replay_quote
from app.ruleset_cache import cache
from app.store.db import pool
from app.store.quotes import save_quote, get_quote
from app.store.facts import fetch_facts
router = APIRouter(prefix='/quotes')

@router.post('',status_code=201)
def create(response:Response,body:dict=Body(...)):
    for key in ('customer_id','branch_id'):
        if not isinstance(body.get(key),str) or not body[key]:
            raise ValidationFailure([f'{key}: must be a non-empty string'])
    cart=build_cart(body.get('lines'))
    snap=cache.current
    if snap is None:
        raise HTTPException(503,'Snapshot unavailable')
    with pool.connection() as c:
        facts=fetch_facts(c,body['customer_id'],body['branch_id'],cart,snap)
    start=perf_counter()
    result=price(cart,snap,facts,SEARCH_MAX_NODES)
    response.headers['X-Pricing-Ms']=f'{(perf_counter()-start)*1000:.3f}'
    with pool.connection() as c:
        return save_quote(c,body['customer_id'],body['branch_id'],snap.version,body['lines'],{**facts.to_dict(), 'search_max_nodes': SEARCH_MAX_NODES},result)

@router.get('/{quote_id}')
def get(quote_id:UUID):
    with pool.connection() as c:
        row=get_quote(c,quote_id)
    if row is None:
        raise HTTPException(404,'Quote not found')
    return row

@router.get('/{quote_id}/replay')
def replay(quote_id: UUID):
    with pool.connection() as c:
        row = get_quote(c, quote_id)
    if row is None:
        raise HTTPException(404, 'Quote not found')
    snapshot = cache.get(row['version'])
    if snapshot is None:
        raise HTTPException(503, 'Historical ruleset unavailable')
    return replay_quote(row, snapshot)

@router.get('/{quote_id}/lines/{line_id}/refund')
def refund(quote_id: UUID, line_id: str, qty: int | None = None):
    from app.engine.refund import line_refund
    with pool.connection() as c:
        row = get_quote(c, quote_id)
    if row is None:
        raise HTTPException(404, 'Quote not found')
    for line in row['result']['lines']:
        if line['line_id'] == line_id:
            return {'quote_id': quote_id, **line_refund(line, qty)}
    raise HTTPException(404, 'Line not found')
