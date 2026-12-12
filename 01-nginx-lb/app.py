import json
import os
import uuid
import redis
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

app = FastAPI()

INSTANCE = os.getenv("INSTANCE_NAME", "local-server")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
cache = redis.Redis.from_url(REDIS_URL, decode_responses=True)


class OrderRequest(BaseModel):
    item: str
    amount: int


@app.get("/health")
def health():
    try:
        cache.ping()
        return {"status": "healthy", "served_by": INSTANCE}
    except Exception:
        raise HTTPException(status_code=503, detail="Redis is unavailable")


@app.post("/orders")
def create_order(
    order: OrderRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
):
    # Step 1: Try to claim the lock atomically (only ONE request can get True)
    claimed = cache.set(idempotency_key, "PROCESSING", nx=True, ex=30)

    # Step 2: If another request already claimed this key, inspect what is stored
    if not claimed:
        saved = cache.get(idempotency_key)
        if saved == "PROCESSING":
            raise HTTPException(
                status_code=409,
                detail="Order is still being processed, retry in a second",
            )
        receipt = json.loads(saved)
        receipt["replayed"] = True
        receipt["served_by"] = INSTANCE
        return receipt

    # Step 3: Only the winning request reaches here — create & save the receipt
    try:
        receipt = {
            "order_id": f"ord_{uuid.uuid4().hex[:8]}",
            "item": order.item,
            "amount": order.amount,
            "processed_by": INSTANCE,
            "served_by": INSTANCE,
            "replayed": False,
        }
        cache.set(idempotency_key, json.dumps(receipt), ex=86400)
        return receipt
    except Exception:
        cache.delete(idempotency_key)
        raise