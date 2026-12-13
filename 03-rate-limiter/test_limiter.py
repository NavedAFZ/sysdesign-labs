import time
import urllib.error
import urllib.request


def hit_endpoint(user_id: str = "naved"):
    req = urllib.request.Request(
        "http://localhost:8000/search",
        headers={"X-User-ID": user_id},
    )
    try:
        with urllib.request.urlopen(req) as resp:
            remaining = resp.headers.get("X-RateLimit-Remaining")
            print(f"200 OK  | Remaining tokens: {remaining}")
    except urllib.error.HTTPError as e:
        retry_after = e.headers.get("Retry-After")
        print(f"{e.code} BLOCKED | Retry-After: {retry_after}s")


print("--- 1. Firing burst of 7 requests (Bucket Capacity = 5) ---")
for i in range(1, 8):
    print(f"Request #{i}: ", end="")
    hit_endpoint()

print("\n--- 2. Sleeping 2.2 seconds (Refill Rate = 1 token/sec) ---")
time.sleep(2.2)

print("--- 3. Firing 3 more requests after refill ---")
for i in range(8, 11):
    print(f"Request #{i}: ", end="")
    hit_endpoint()