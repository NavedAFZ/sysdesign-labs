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