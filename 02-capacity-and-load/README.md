# 02 — Back-of-the-Envelope Estimation & Tail Latency Benchmark

Practical implementation of capacity planning (QPS, 5-year storage, Little's Law) paired with a plain-Python HTTP load benchmark measuring `p50` median and `p95` tail latency with client-side timeout budgets.

## What's Inside

* **`estimator.py`**: Calculates average/peak read & write QPS, 5-year storage footprint in TB, and required concurrent worker slots using Little's Law ($L = \lambda \times W$).
* **`load_test.py`**: Sends sequential `POST /orders` traffic with unique `Idempotency-Key` headers against the load-balanced FastAPI + Nginx stack (`01-nginx-lb`), enforcing a strict client timeout and reporting `p50` and `p95` response latencies.

## Key Takeaways

1. **Worker Saturation ($L = \lambda \times W$):** For $1\text{M}$ DAU ($360$ combined Peak QPS), a fast $50\text{ ms}$ API requires only **18 concurrent workers**, whereas the exact same traffic hitting a slow $2.5\text{ s}$ upstream LLM jumps to **900 concurrent workers**—demonstrating why slow AI calls must be isolated with strict timeouts or async background queues.
2. **Tail Latency Over Averages:** Measuring `p95` exposes worst-case spikes caused by connection pooling, locks, or upstream jitter that simple averages hide.

## How to Run

```bash
# 1. Run the capacity & Little's Law estimator
python3 estimator.py

# 2. Start the Nginx + FastAPI + Redis stack in another terminal
cd ../01-nginx-lb && docker compose up -d

# 3. Run the p50/p95 benchmark against http://localhost:8080/orders
cd ../02-capacity-and-load && python3 load_test.py

# 4. Stop the containers when finished
cd ../01-nginx-lb && docker compose down