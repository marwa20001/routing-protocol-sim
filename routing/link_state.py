"""Link-state routing (OSPF-style): flood link-state advertisements, run Dijkstra.

Each router originates an LSA listing its neighbours and costs, with a
sequence number. Routers forward an LSA to all neighbours except the one it
came from, only if it is newer than what they hold. After flooding, every
router has the same link-state database and computes shortest paths alone.
"""

from __future__ import annotations

import heapq
from collections import deque

from .topology import Topology


def dijkstra(graph: dict, source: str):
    """Return (distance, first hop) to every reachable destination. Ties break by router name."""
    dist = {source: 0}
    first: dict[str, str | None] = {source: None}
    heap = [(0, source, None)]
    done = set()
    while heap:
        d, u, hop = heapq.heappop(heap)
        if u in done:
            continue
        done.add(u)
        first[u] = hop
        for v, c in sorted(graph.get(u, {}).items()):
            nd = d + c
            nh = v if u == source else hop
            if v not in done and (nd < dist.get(v, float("inf")) or (nd == dist.get(v) and nh < (first.get(v) or "~"))):
                dist[v] = nd
                first[v] = nh
                heapq.heappush(heap, (nd, v, nh))
    return dist, first


class LinkStateNetwork:
    def __init__(self, topo: Topology):
        self.topo = topo
        self.seq = {r: 0 for r in topo.routers}
        self.lsdb = {r: {} for r in topo.routers}  # router -> {origin: (seq, links)}
        self.messages = 0

    def originate(self, router: str):
        self.seq[router] = self.seq.get(router, 0) + 1
        lsa = (router, self.seq[router], dict(self.topo.neighbours(router)))
        self._flood(router, lsa, came_from=None)

    def _flood(self, start, lsa, came_from):
        queue = deque([(start, lsa, came_from)])
        while queue:
            at, (origin, seq, links), prev = queue.popleft()
            held = self.lsdb.setdefault(at, {}).get(origin)
            if held and held[0] >= seq:
                continue
            self.lsdb[at][origin] = (seq, links)
            for n in self.topo.neighbours(at):
                if n != prev:
                    self.messages += 1
                    queue.append((n, (origin, seq, links), at))

    def converge(self):
        for r in self.topo.routers:
            self.originate(r)
        return self

    def graph_seen_by(self, router: str) -> dict:
        """Two-way connectivity check, as OSPF does: use a link only if both ends report it."""
        db = {o: links for o, (_, links) in self.lsdb[router].items()}
        return {o: {n: c for n, c in links.items() if o in db.get(n, {})} for o, links in db.items()}

    def table(self, router: str) -> dict:
        dist, first = dijkstra(self.graph_seen_by(router), router)
        return {d: (first[d], dist[d]) for d in dist if d != router}

    def link_changed(self, a: str, b: str):
        """After a topology change, the two routers at the ends re-originate their LSAs."""
        before = self.messages
        for r in (a, b):
            if r in self.topo.links:
                self.originate(r)
        return self.messages - before
