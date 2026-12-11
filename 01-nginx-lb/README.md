# Lab 01: Stateless Horizontal Scaling, Nginx Round-Robin Load Balancing & Idempotent POST APIs

> **Sprint Day 1 Applied System Design Lab** (`sysdesign-labs/01-nginx-lb`)  
> **Core Concepts:** Stateless Web Tier, Horizontal Scaling, Reverse Proxy / Round-Robin Load Balancing, Shared State via Redis, and Idempotency-Key Middleware.

---

## 1. Problem Statement & Why This Matters

When traffic exceeds single-server capacity, **vertical scaling** (upgrading CPU/RAM on one machine) hits physical and cost ceilings and leaves a Single Point of Failure (SPOF). **Horizontal scaling** solves this by placing multiple identical application instances behind a Load Balancer.

However, running multiple servers introduces two distributed-systems challenges:
1. **Local State Breaks Across Nodes:** If `Server-1` stores user sessions or processed request IDs in its local RAM, `Server-2` cannot see them when the Load Balancer routes the next request there. Web servers must remain **stateless**, storing shared state in an external datastore like **Redis**.
2. **Network Retries Cause Duplicate Writes:** If a client times out waiting for `POST /orders` and retries, Nginx may route the retry to `Server-2`. Without an **Idempotency-Key**, the system processes the order or payment twice.

---

## 2. Architecture Overview

```text
                        ┌─────────────────────────┐
                        │     Client (curl)       │
                        └────────────┬────────────┘
                                     │ HTTP :8080
                                     ▼
                        ┌─────────────────────────┐
                        │   Nginx Reverse Proxy   │
                        │ (Round-Robin Upstream)  │
                        └───┬─────────────────┬───┘
                            │                 │
              Request 1, 3  │                 │  Request 2, 4
                            ▼                 ▼
               ┌──────────────────┐     ┌──────────────────┐
               │   FastAPI App 1  │     │   FastAPI App 2  │
               │ (INSTANCE=app-1) │     │ (INSTANCE=app-2) │
               └────────┬─────────┘     └────────┬─────────┘
                        │                        │
                        └───────────┬────────────┘
                                    │ Read / Write Idempotency Keys
                                    ▼
                        ┌─────────────────────────┐
                        │   Redis (Shared State)  │
                        │   Key: idem:<uuid>      │
                        └─────────────────────────┘
```

### Component Responsibilities
* **Nginx (`nginx:alpine`):** Single entry point on port `8080`, distributing incoming HTTP traffic evenly across `app1` and `app2` using default **Round-Robin** routing.
* **FastAPI Containers (`app1`, `app2`):** Two identical, **stateless** Python API instances distinguished only by their `INSTANCE_NAME` environment variable.
* **Redis (`redis:7-alpine`):** Shared external state store holding `Idempotency-Key` records (`idem:<uuid>`) with a 24-hour TTL (`EX 86400`).

---

## 3. Directory Structure

```text
01-nginx-lb/
├── app.py                # Stateless FastAPI service + Idempotency-Key check
├── Dockerfile            # Container image definition for FastAPI instances
├── nginx.conf            # Reverse proxy upstream & round-robin routing config
├── docker-compose.yml    # Orchestrates Nginx, app1, app2, and Redis
└── README.md             # Architecture, test scenarios & trade-off notes
```

---

## 4. Setup & Running Locally

### Start All Containers
```bash
cd ~/projects/sysdesign-labs/01-nginx-lb
docker compose up --build -d
```

### Stop & Clean Up Containers
```bash
docker compose down
```

---

## 5. Test Scenarios & Verification Matrix

| # | Scenario | Endpoint & Input | Expected Status | Expected Behavior |
| :--- | :--- | :--- | :--- | :--- |
| **TC-01** | **Round-Robin Load Distribution** | 4 consecutive `GET /` requests | `200 OK` | `served_by` alternates strictly: `Server-1` → `Server-2` → `Server-1` → `Server-2`. |
| **TC-02** | **Missing `Idempotency-Key` Header** | `POST /orders` with valid JSON body, no `Idempotency-Key` header | `400 Bad Request` | Rejected immediately with `{"detail": "Missing required Idempotency-Key header"}`. |
| **TC-03** | **Invalid Request Payload Schema** | `POST /orders` with `{"item": "Mouse", "amount": "abc"}` | `422 Unprocessable Entity` | Pydantic rejects non-integer `amount` before executing business logic. |
| **TC-04** | **Initial Order Creation (Cache Miss)** | `POST /orders` with `Idempotency-Key: req-999` | `200 OK` | Creates new `order_id`, sets `"replayed": false`, writes `idem:req-999` to Redis with 24h TTL. |
| **TC-05** | **Cross-Server Duplicate Retry (Cache Hit)** | Repeat `POST /orders` with `Idempotency-Key: req-999` | `200 OK` | Routed by Nginx to the *other* container (`Server-2`), returns identical `order_id` with `"replayed": true`. |
| **TC-06** | **Distinct Idempotency Key Isolation** | `POST /orders` with `Idempotency-Key: req-1000` | `200 OK` | Treated as a brand-new order with a distinct `order_id` and `"replayed": false`. |
| **TC-07** | **Single-Node Crash Failover** | Stop `app1` container (`docker stop 01-nginx-lb-app1-1`), then send `GET /` | `200 OK` | Nginx detects dead upstream and serves all traffic via `Server-2` with zero downtime. |

---

## 6. Copy-Paste Test Commands

### TC-01: Round-Robin Load Distribution
```bash
for i in {1..4}; do curl -s http://localhost:8080/; echo ""; done
```

### TC-02: Missing `Idempotency-Key` Guard (`400 Bad Request`)
```bash
curl -i -s -X POST http://localhost:8080/orders \
  -H "Content-Type: application/json" \
  -d '{"item": "Wireless Mouse", "amount": 1200}'
```

### TC-03: Payload Type Validation (`422 Unprocessable Entity`)
```bash
curl -i -s -X POST http://localhost:8080/orders \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: req-bad-body" \
  -d '{"item": "Wireless Mouse", "amount": "not-a-number"}'
```

### TC-04 & TC-05: Initial Creation + Cross-Server Duplicate Replay
Run this command **twice** in a row:
```bash
curl -s -X POST http://localhost:8080/orders \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: req-999" \
  -d '{"item": "Mechanical Keyboard", "amount": 4500}'
echo ""
```
* **1st Run Output:** `"processed_by": "Server-1"`, `"served_by": "Server-1"`, `"replayed": false`
* **2nd Run Output:** `"processed_by": "Server-1"`, `"served_by": "Server-2"`, `"replayed": true` (same `order_id`)

### TC-06: Distinct Key Creates a Separate Order
```bash
curl -s -X POST http://localhost:8080/orders \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: req-1000" \
  -d '{"item": "USB-C Hub", "amount": 2200}'
echo ""
```

### TC-07: Single-Node Failover Simulation
```bash
docker stop 01-nginx-lb-app1-1
for i in {1..3}; do curl -s http://localhost:8080/; echo ""; done
docker compose down
```

---

## 7. System Design Trade-Offs (Interview Notes)

| Decision | Why We Chose It | Production Limitation / Upgrade Path |
| :--- | :--- | :--- |
| **Round-Robin Routing** | Simple, zero-state distribution when requests have uniform latency. | If endpoints vary widely in CPU/LLM duration, switch to **Least Connections** (`least_conn`) so slow requests do not pile up on one instance. |
| **Redis `GET` -> `SET` Pattern** | Clean and fast for sequential client retries after network timeouts. | **Concurrent Race Condition:** Two identical requests arriving at the exact same millisecond could both miss `cache.get` before either calls `cache.set`. Production APIs use atomic `SET key "IN_PROGRESS" NX EX 30` locking and reject payload mismatches with `409 Conflict`. |
| **Single Nginx Proxy** | Ideal for local lab verification. | In production, deploy redundant load balancers behind **DNS Round-Robin** or a managed **Cloud ALB