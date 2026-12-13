import time
import redis
from fastapi import FastAPI, Header, HTTPException, Response

app = FastAPI(title="Day 3 Token Bucket Rate Limiter")
r = redis.Redis(host="localhost", port=6379, decode_responses=True, socket_timeout=0.2)

# Atomic Lua script: calculates lazy refill, checks capacity, and updates Redis in one step
TOKEN_BUCKET_LUA = """
local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local now = tonumber(ARGV[3])

local data = redis.call("HMGET", key, "tokens", "last_refill")
local tokens = tonumber(data[1])
local last_refill = tonumber(data[2])

if tokens == nil then
    tokens = capacity
    last_refill = now
else
    local elapsed = math.max(0, now - last_refill)
    tokens = math.min(capacity, tokens + (elapsed * refill_rate))
    last_refill = now
end

local allowed = 0
local retry_after = 0

if tokens >= 1 then
    tokens = tokens - 1
    allowed = 1
else
    retry_after = math.ceil((1 - tokens) / refill_rate)
end

redis.call("HMSET", key, "tokens", tokens, "last_refill", last_refill)
redis.call("EXPIRE", key, math.ceil(capacity / refill_rate) * 2)

return {allowed, math.floor(tokens), retry_after}
"""

token_bucket_script = r.register_script(TOKEN_BUCKET_LUA)

BUCKET_CAPACITY = 5      # Max burst of 5 requests
REFILL_PER_SEC = 1.0     # Refills 1 token every 1 second


def check_rate_limit(client_id: str) -> tuple[bool, int, int]:
    key = f"rate_limit:{client_id}"
    try:
        allowed, remaining, retry_after = token_bucket_script(
            keys=[key],
            args=[BUCKET_CAPACITY, REFILL_PER_SEC, time.time()],
        )
        return bool(allowed), int(remaining), int(retry_after)
    except redis.RedisError:
        # Production hardening: Fail-open if Redis is unreachable so legitimate traffic isn't blocked
        return True, BUCKET_CAPACITY, 0


@app.get("/search")
def search(response: Response, x_user_id: str = Header(default="anonymous")):
    allowed, remaining, retry_after = check_rate_limit(x_user_id)

    response.headers["X-RateLimit-Limit"] = str(BUCKET_CAPACITY)
    response.headers["X-RateLimit-Remaining"] = str(remaining)

    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Slow down and retry later.",
            headers={
                "X-RateLimit-Limit": str(BUCKET_CAPACITY),
                "X-RateLimit-Remaining": "0",
                "Retry-After": str(retry_after),
            },
        )

    return {"status": "ok", "user": x_user_id, "remaining_tokens": remaining}