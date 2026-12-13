# 03 — Distributed Token Bucket Rate Limiter (Redis + Atomic Lua)

Production-hardened per-user rate limiter built with FastAPI and Redis, using an atomic Lua script to eliminate race conditions under concurrent traffic and a fail-open safety net so Redis outages do not take down the API.

## What's Inside

* **`docker-compose.yml`**: Standalone Redis 7 container (`port 6379`) so this lab runs independently.
* **`rate_limiter.py`**: FastAPI service (`GET /search`) implementing a lazy-refill Token Bucket (`capacity = 5`, `refill_rate = 1 token/sec`) executed atomically via Redis Lua (`EVALSHA`), returning `429 Too Many Requests` with standard `X-RateLimit-*` and `Retry-After` headers.
* **`test_limiter.py`**: Plain-Python verification script firing a 7-request burst (proving 5 succeed and 2 block with `429`), sleeping `2.2s`, and verifying automatic token refill recovery.

## Key Takeaways

1. **Atomic Execution via Lua:** Reading tokens and updating counts in two separate Python-to-Redis calls creates a race condition under simultaneous requests. Running the refill and deduction math inside a single Redis Lua script makes the check-and-decrement indivisible.
2. **Lazy Refill (`O(1)` Memory):** Instead of running a background timer for every user, tokens are calculated on demand from `elapsed * refill_rate` using just two hash fields (`tokens` and `last_refill`) with an automatic TTL (`EXPIRE`).
3. **Fail-Open Resilience:** Wrapping the Redis call in a `try/except redis.RedisError` block with a strict `200 ms` socket timeout ensures that if Redis becomes unreachable, legitimate traffic still flows rather than failing with `500 Internal Server Error`.

## How to Run

1. **Start Redis and the FastAPI server (Terminal 1):**
   ```bash
   docker compose up -d
   python3 -m venv .venv && source .venv/bin/activate
   pip install fastapi uvicorn redis
   uvicorn rate_limiter:app --port 8000