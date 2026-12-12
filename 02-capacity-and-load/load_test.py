import json
import time
import urllib.request
import uuid


def run_benchmark(url="http://localhost:8080/orders", total_requests=50, timeout_sec=1.0):
    latencies_ms = []
    failures = 0

    for _ in range(total_requests):
        body = json.dumps({"item": "TestItem", "amount": 100}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Idempotency-Key": f"bench-{uuid.uuid4().hex}",
            },
            method="POST",
        )

        start = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=timeout_sec) as response:
                response.read()
                elapsed_ms = (time.perf_counter() - start) * 1000
                latencies_ms.append(elapsed_ms)
        except Exception:
            failures += 1

    if not latencies_ms:
        print("All requests failed—make sure 01-nginx-lb is running on port 8080.")
        return

    latencies_ms.sort()
    p50 = latencies_ms[int(len(latencies_ms) * 0.50)]
    p95 = latencies_ms[int(len(latencies_ms) * 0.95)]

    print(f"Target:     {url}")
    print(f"Completed:  {len(latencies_ms)}/{total_requests} | Failed/Timed out: {failures}")
    print(f"p50 Median: {p50:.2f} ms")
    print(f"p95 Tail:   {p95:.2f} ms")


run_benchmark()