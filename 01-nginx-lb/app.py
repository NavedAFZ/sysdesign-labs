import os
import json
import uuid
import redis
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

app = FastAPI()

# Read container name & Redis URL from environment variables (like ENV[] in Rails)
INSTANCE = os.getenv("INSTANCE_NAME", "local-server")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
cache = redis.Redis.from_url(REDIS_URL, decode_responses=True)


class OrderRequest(BaseModel):
    item: str
    amount: int


@app.get("/")
def health_check():
    return {
        "message": "Hello from a stateless server!",
        "served_by": INSTANCE,
    }


@app.post("/orders")
def create_order(
    order: OrderRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    # 1. Enforce Idempotency-Key header on mutating POST requests
    if not idempotency_key:
        raise HTTPException(
            status_code=400,
            detail="Missing required Idempotency-Key header",
        )

    redis_key = f"idem:{idempotency_key}"

    # 2. Check shared Redis store: did Server-1 OR Server-2 already process this key?
    cached_response = cache.get(redis_key)
    if cached_response:
        data = json.loads(cached_response)
        data["replayed"] = True
        data["served_by"] = INSTANCE
        return data

    # 3. First time seeing this key -> execute business logic (create order)
    result = {
        "order_id": f"ord_{uuid.uuid4().hex[:8]}",
        "item": order.item,
        "amount": order.amount,
        "processed_by": INSTANCE,
        "served_by": INSTANCE,
        "replayed": False,
    }

    # 4. Save result in Redis for 24 hours (86400 seconds) so retries across any node replay it
    cache.set(redis_key, json.dumps(result), ex=86400)
    return result