from fastapi import APIRouter, Depends, HTTPException
from app.api.exact_json import decimal_body, OBJECT_BODY
from app.engine.compile import compile_rules
from app.engine.simulate import parse_request, simulate_quotes
from app.ruleset_cache import cache
from app.store.db import pool
from app.store.quotes import simulation_quotes

router = APIRouter()


@router.post('/simulate', openapi_extra=OBJECT_BODY)
def simulate(body: dict = Depends(decimal_body)):
    ids = parse_request(body)
    if 'rules' in body:
        snapshot = compile_rules(body['rules'], 0)
    else:
        snapshot = cache.get(body['version'])
        if snapshot is None:
            raise HTTPException(404, 'Ruleset not found')
    with pool.connection() as c:
        rows = simulation_quotes(c, ids, body.get('last_n'))
    if ids is not None and len(rows) != len(ids):
        raise HTTPException(404, 'One or more quotes not found')
    return simulate_quotes(rows, snapshot)
