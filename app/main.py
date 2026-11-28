from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from psycopg import OperationalError
from psycopg_pool import PoolTimeout
from app import config
from app.engine.model import ValidationFailure
from app.store.db import pool,migrate
from app.ruleset_cache import cache
from app.api import rulesets, quotes, redemptions, simulation

@asynccontextmanager
async def lifespan(app):
    pool.open(wait=True)
    try:
        migrate()
        cache.start()
        yield
    finally:
        cache.stop()
        pool.close()

app=FastAPI(title='Promotion & Pricing Engine',lifespan=lifespan)
app.include_router(rulesets.router)
app.include_router(quotes.router)
app.include_router(redemptions.router)
app.include_router(simulation.router)

@app.exception_handler(ValidationFailure)
async def validation(request:Request,exc:ValidationFailure):
    return JSONResponse(status_code=422,content={'error':{'code':'VALIDATION','message':str(exc),'details':exc.errors}})

@app.exception_handler(HTTPException)
async def http_error(request:Request,exc:HTTPException):
    return JSONResponse(status_code=exc.status_code,content={'error':{'code':{404:'NOT_FOUND',409:'CLAIM_LOST',503:'DB_UNAVAILABLE'}.get(exc.status_code,'VALIDATION'),'message':str(exc.detail)}})

@app.exception_handler(OperationalError)
@app.exception_handler(PoolTimeout)
async def unavailable(request:Request,exc:Exception):
    return JSONResponse(status_code=503,content={'error':{'code':'DB_UNAVAILABLE','message':'Database unavailable'}})

@app.get('/healthz')
def healthz():
    return {'status':'ok','replica':config.REPLICA_ID}

@app.get('/readyz')
def readyz():
    if cache.current is None:
        raise HTTPException(503,'Snapshot unavailable')
    with pool.connection(timeout=1) as c:
        c.execute('SELECT 1')
    return {'status':'ready','version':cache.current.version}
