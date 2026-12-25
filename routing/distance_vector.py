"""Distance-vector routing (RIP-style Bellman-Ford) in synchronous rounds.

Every round, each router sends its distance vector to each neighbour and
recomputes routes from the vectors it received. Options:

* split horizon: do not advertise a route back to the neighbour it was learned from;
* poisoned reverse: advertise it back with distance "infinity" instead.

Infinity is 16, as in RIP, so count-to-infinity ends after a bounded number of rounds.
"""

from __future__ import annotations

from .topology import Topology

INF = 16


class DistanceVectorNetwork:
    def __init__(self, topo: Topology, mode: str = "plain", infinity: int = INF):
        if mode not in ("plain", "split_horizon", "poisoned_reverse"):
            raise ValueError("mode must be plain, split_horizon or poisoned_reverse")
        self.topo, self.mode, self.inf = topo, mode, infinity
        # table[r][dest] = (cost, next_hop)
        self.table = {r: {r: (0, r)} for r in topo.routers}
        self.messages = 0
        self.rounds = 0

    def _vector_for(self, sender: str, receiver: str) -> dict:
        out = {}
        for dest, (cost, hop) in self.table[sender].items():
            if hop == receiver and dest != sender:
                if self.mode == "split_horizon":
                    continue
                if self.mode == "poisoned_reverse":
                    cost = self.inf
            out[dest] = cost
        return out

    def step(self) -> bool:
        """One synchronous round. Returns True if any table changed."""
        inbox = {r: {} for r in self.topo.routers}
        for r in self.topo.routers:
            for n in self.topo.neighbours(r):
                inbox[n][r] = self._vector_for(r, n)
                self.messages += 1
        changed = False
        for r in self.topo.routers:
            new = {r: (0, r)}
            dests = set().union(*inbox[r].values()) if inbox[r] else set()
            for d in sorted(dests - {r}):
                best = (self.inf, None)
                for n, vec in sorted(inbox[r].items()):
                    if d in vec:
                        c = min(self.inf, self.topo.neighbours(r)[n] + vec[d])
                        if c < best[0]:
                            best = (c, n)
                if best[0] < self.inf:
                    new[d] = best
                elif d in self.table[r] and self.table[r][d][0] < self.inf:
                    new[d] = (self.inf, None)  # advertise unreachable once
            if new != self.table[r]:
                changed = True
            self.table[r] = {d: v for d, v in new.items() if v[0] < self.inf or d in self.table[r]}
        self.rounds += 1
        return changed

    def converge(self, max_rounds: int = 100) -> int:
        start = self.rounds
        while self.step():
            if self.rounds - start >= max_rounds:
                raise RuntimeError("did not converge")
        return self.rounds - start - 1  # rounds that changed something

    def routes(self, router: str) -> dict:
        return {d: (h, c) for d, (c, h) in self.table[router].items() if d != router and c < self.inf}


def trace_path(next_hop, src: str, dst: str, limit: int = 64):
    """Follow next hops; ``next_hop(router, dst)`` returns the hop or None. Detects loops."""
    path, at, seen = [src], src, {src}
    while at != dst:
        nxt = next_hop(at, dst)
        if nxt is None:
            return path, "unreachable"
        if nxt in seen or len(path) > limit:
            return path + [nxt], "loop"
        path.append(nxt)
        seen.add(nxt)
        at = nxt
    return path, "ok"
