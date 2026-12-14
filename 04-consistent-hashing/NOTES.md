cat << 'EOF' > ~/projects/sysdesign-labs/04-consistent-hashing/NOTES.md
# 04 — Consistent Hashing: The Clock Face Mental Model

Forget big hash numbers for a second. Imagine a **clock face numbered `0` to `100`** and three Redis cache servers.

---

## 1. Placing Servers on the Clock (`0` to `100`)

We hash each server's name to get a number between `0` and `100`, and pin them onto the clock:
* **`redis-1`** lands at **`20`**
* **`redis-2`** lands at **`50`**
* **`redis-3`** lands at **`85`**

---

## 2. Routing a User (`Walk Clockwise`)

Suppose `"user_session:42"` logs in. We hash `"user_session:42"` to get a spot on the clock.

> **The One Simple Rule:** Put your finger on the user's number and **walk clockwise** until you hit the first server pin. That server owns the data.

* User hashes to **`10`** $\rightarrow$ walk clockwise $\rightarrow$ hits **`redis-1` (`20`)**.
* User hashes to **`35`** $\rightarrow$ walk clockwise $\rightarrow$ hits **`redis-2` (`50`)**.
* User hashes to **`70`** $\rightarrow$ walk clockwise $\rightarrow$ hits **`redis-3` (`85`)**.
* User hashes to **`92`** $\rightarrow$ walk clockwise past `100` (wrap around `0`) $\rightarrow$ hits **`redis-1` (`20`)**.

---

## 3. Scaling Up (`Adding redis-4`)

Traffic grows, so we add **`redis-4`**, which hashes to **`65`** on the clock:
* User at **`10`** still walks clockwise to **`redis-1` (`20`)** *(untouched)*
* User at **`35`** still walks clockwise to **`redis-2` (`50`)** *(untouched)*
* User at **`92`** still wraps around to **`redis-1` (`20`)** *(untouched)*
* **Only** users sitting between `50` and `65` now hit **`redis-4` (`65`)** instead of `redis-3` (`85`).

**Result:** **~75% of cached keys stay untouched** (`1 / (N + 1) = 25%` move), whereas naive `hash(key) % N` remaps **~75% of all keys** and triggers a database cache-miss storm.

---

## 4. Handling a Server Crash (`Removing redis-2`)

If **`redis-2` (`50`)** crashes and gets pulled off the clock:
* Users at **`35`** simply keep walking clockwise past `50` and land on **`redis-3` (`85`)**.
* Users on `redis-1` and `redis-3` are completely unaffected.

---

## 5. Why Virtual Nodes (`vnodes`) Are Needed

If we only put **1 pin per server** on the clock, pure bad luck could place `redis-1`, `redis-2`, and `redis-3` at `10`, `15`, and `20`—forcing `redis-1` (`10`) to handle **90% of the clock** (`21` all the way around to `10`).

* **The Fix:** Give each physical server **100 pins** (`redis-1#vnode0` ... `redis-1#vnode99`) scattered all over the clock.
* Now the pins alternate evenly around the circle, giving each of the 4 servers **~25% of all keys**.

---

## 6. How `consistent_hash.py` Maps to the Clock

| Clock Concept | Python Code (`consistent_hash.py`) | What It Does |
| :--- | :--- | :--- |
| **The Clock (`0` to `4.29B`)** | `hash_fn(value)` | Deterministically turns any string (`"redis-1"` or `"user_session:42"`) into a fixed spot on the circle. |
| **The Pins on the Clock** | `self.ring` (list) + `self.pos_to_node` (dict) | `self.ring` keeps all sorted pin numbers (`[10, 20, 50, 65, 85]`); `self.pos_to_node` maps each pin back to its server name. |
| **"Walk Clockwise"** | `idx = bisect.bisect_right(self.ring, pos)` | Binary-searches `self.ring` in $O(\log V)$ time to find the very next pin clockwise (`> pos`). |
| **"Wrap Around Past 12 O'Clock"** | `if idx == len(self.ring): idx = 0` | If `pos` is `92` (larger than the last pin `85`), wraps clockwise back to pin index `0` (`20`). |

---

## 7. Run & Verify

```bash
python3 consistent_hash.py