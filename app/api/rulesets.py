from fastapi import APIRouter, Body, HTTPException
from app.store.db import pool
from app.store import rulesets
router = APIRouter(prefix='/rulesets')

@router.post('', status_code=201)
def create(body: dict = Body(...)):
    with pool.connection() as c:
        version = rulesets.insert_ruleset(c,body.get('rules'))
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
