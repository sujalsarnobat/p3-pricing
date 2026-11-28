from fastapi import FastAPI

from app import config

app = FastAPI(title="Promotion & Pricing Engine")


@app.get("/healthz")
def healthz():
    return {"status": "ok", "replica": config.REPLICA_ID}
