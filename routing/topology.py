"""Undirected weighted network topology."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field


@dataclass
class Topology:
    links: dict = field(default_factory=dict)  # router -> {neighbour: cost}

    def add_link(self, a: str, b: str, cost: int = 1):
        if a == b or cost <= 0:
            raise ValueError("links join two different routers with a positive cost")
        self.links.setdefault(a, {})[b] = cost
        self.links.setdefault(b, {})[a] = cost

    def remove_link(self, a: str, b: str):
        if b not in self.links.get(a, {}):
            raise KeyError(f"no link {a}-{b}")
        del self.links[a][b]
        del self.links[b][a]

    def set_cost(self, a, b, cost):
        self.remove_link(a, b)
        self.add_link(a, b, cost)

    @property
    def routers(self) -> list[str]:
        return sorted(self.links)

    def neighbours(self, r) -> dict:
        return self.links.get(r, {})

    def copy(self) -> "Topology":
        return Topology({r: dict(n) for r, n in self.links.items()})

    @classmethod
    def from_edges(cls, edges):
        t = cls()
        for a, b, c in edges:
            t.add_link(a, b, c)
        return t

    @classmethod
    def load(cls, path):
        with open(path) as f:
            return cls.from_edges(json.load(f)["links"])

    @classmethod
    def random(cls, n: int, extra_links: int, seed: int = 0, max_cost: int = 10):
        """Connected random topology: a random spanning tree plus extra links."""
        r = random.Random(seed)
        names = [f"R{i}" for i in range(n)]
        t = cls()
        for i in range(1, n):
            t.add_link(names[i], names[r.randrange(i)], r.randint(1, max_cost))
        added = 0
        while added < extra_links:
            a, b = r.sample(names, 2)
            if b not in t.neighbours(a):
                t.add_link(a, b, r.randint(1, max_cost))
                added += 1
        return t
