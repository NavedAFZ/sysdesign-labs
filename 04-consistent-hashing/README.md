# 04 — Consistent Hashing Ring with Virtual Nodes

Zero-dependency Python implementation of a 32-bit Consistent Hash Ring with virtual nodes (`vnodes`), demonstrating why distributed caches and partitioned databases avoid modulo hashing (`hash(key) % N`) during cluster scaling events.

## What's Inside

* **`consistent_hash.py`**: Implements `ConsistentHashRing` using deterministic MD5 32-bit hashing and `bisect` binary search ($O(\log V)$ lookup), alongside a 10,000-key benchmark comparing naive modulo routing against consistent hashing when scaling from 3 to 4 nodes.

## Key Takeaways

1. **Minimizing Cache-Miss Storms:** Scaling a 3-node cluster to 4 nodes under `hash(key) % N` remaps **~75% of all keys**, flooding the backing database with sudden cache misses. Consistent hashing limits remapping to **~25% ($\approx \frac{1}{N+1}$)**—only the keys inherited by the newly added node.
2. **Load Balance via Virtual Nodes:** Mapping each physical server to `100` virtual positions around the ring eliminates random clustering ("hot spots"), distributing keys evenly (~25% per node across 4 servers).
3. **Deterministic Hashing:** Using `hashlib.md5` instead of Python's built-in `hash()` guarantees identical ring positions across processes and restarts.

## How to Run

```bash
python3 consistent_hash.py