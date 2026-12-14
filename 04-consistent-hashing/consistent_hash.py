import bisect
import hashlib
from collections import Counter


def hash_fn(value: str) -> int:
    """Deterministic 32-bit integer hash using MD5 (immune to Python's randomized hash() seed)."""
    digest = hashlib.md5(value.encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


class ConsistentHashRing:
    def __init__(self, nodes: list[str], vnodes: int = 100):
        self.vnodes = vnodes
        self.ring: list[int] = []               # Sorted hash positions on the 32-bit circle
        self.pos_to_node: dict[int, str] = {}   # Maps each virtual node position -> physical server
        for node in nodes:
            self.add_node(node)

    def add_node(self, node: str) -> None:
        for i in range(self.vnodes):
            vnode_key = f"{node}#vnode{i}"
            pos = hash_fn(vnode_key)
            bisect.insort(self.ring, pos)
            self.pos_to_node[pos] = node

    def remove_node(self, node: str) -> None:
        for i in range(self.vnodes):
            vnode_key = f"{node}#vnode{i}"
            pos = hash_fn(vnode_key)
            idx = bisect.bisect_left(self.ring, pos)
            if idx < len(self.ring) and self.ring[idx] == pos:
                self.ring.pop(idx)
                del self.pos_to_node[pos]

    def get_node(self, key: str) -> str:
        if not self.ring:
            raise ValueError("Hash ring is empty")
        pos = hash_fn(key)
        # Walk clockwise to the first virtual node >= key's hash position
        idx = bisect.bisect_right(self.ring, pos)
        # Wrap around to index 0 if key sits past the largest virtual node on the circle
        if idx == len(self.ring):
            idx = 0
        return self.pos_to_node[self.ring[idx]]


def run_simulation():
    keys = [f"user_session:{i}" for i in range(10_000)]
    initial_nodes = ["redis-1", "redis-2", "redis-3"]
    scaled_nodes = ["redis-1", "redis-2", "redis-3", "redis-4"]

    # --- Experiment 1: Naive Modulo Hashing (hash % N) ---
    mod_before = {k: initial_nodes[hash_fn(k) % len(initial_nodes)] for k in keys}
    mod_after = {k: scaled_nodes[hash_fn(k) % len(scaled_nodes)] for k in keys}
    mod_moved = sum(1 for k in keys if mod_before[k] != mod_after[k])

    # --- Experiment 2: Consistent Hashing (100 Virtual Nodes per server) ---
    ring = ConsistentHashRing(initial_nodes, vnodes=100)
    ring_before = {k: ring.get_node(k) for k in keys}

    ring.add_node("redis-4")
    ring_after = {k: ring.get_node(k) for k in keys}
    ring_moved = sum(1 for k in keys if ring_before[k] != ring_after[k])

    print("=== Scaling 3 -> 4 Nodes Across 10,000 Keys ===")
    print(f"Naive Modulo (hash % N) moved : {mod_moved:,} / 10,000 ({mod_moved / 100:.1f}%)")
    print(f"Consistent Hashing moved      : {ring_moved:,} / 10,000 ({ring_moved / 100:.1f}%)\n")

    print("=== Key Distribution Across 4 Nodes (with 100 vnodes/node) ===")
    counts = Counter(ring_after.values())
    for node in sorted(counts):
        pct = counts[node] / len(keys) * 100
        print(f"  {node}: {counts[node]:,} keys ({pct:.1f}%)")


if __name__ == "__main__":
    run_simulation()