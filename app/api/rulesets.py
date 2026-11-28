from fastapi import APIRouter, Depends, HTTPException
from app.api.exact_json import decimal_body, json_compatible, OBJECT_BODY
from app.engine.compile import compile_rules
from app.store.db import pool
from app.store import rulesets
router = APIRouter(prefix='/rulesets')

@router.post('', status_code=201, openapi_extra=OBJECT_BODY)
def create(body: dict = Depends(decimal_body)):
    raw = body.get('rules')
    compile_rules(raw, 0)  # Validate original types before normalizing for JSONB.
    with pool.connection() as c:
        version = rulesets.insert_ruleset(c, json_compatible(raw))
    return {'version':version}

@router.get('/current')
def current():
    with pool.connection() as c:
        row = rulesets.current(c)
    if row is None:
        raise HTTPException(404,'No published ruleset')
    return row

@router.get('/{version}')
def get(version:int):
    with pool.connection() as c:
        row = rulesets.get_ruleset(c,version)
    if row is None:
        raise HTTPException(404,'Ruleset not found')
    return row

@router.post('/{version}/publish')
def publish(version:int):
    with pool.connection() as c:
        if not rulesets.publish(c,version):
            raise HTTPException(404,'Ruleset not found')
    return {'version':version,'published':True}
