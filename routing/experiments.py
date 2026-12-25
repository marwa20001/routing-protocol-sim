"""Experiments reported in the README.

    python -m routing.experiments
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

from .distance_vector import DistanceVectorNetwork, trace_path
from .link_state import LinkStateNetwork
from .topology import Topology

ROOT = Path(__file__).resolve().parents[1]


def count_to_infinity():
    """A - B - C chain; the B-C link fails. How many rounds until A and B agree C is unreachable?"""
    out = {}
    for mode in ("plain", "split_horizon", "poisoned_reverse"):
        t = Topology.from_edges([("A", "B", 1), ("B", "C", 1)])
        dv = DistanceVectorNetwork(t, mode)
        dv.converge()
        t.remove_link("B", "C")
        msgs = dv.messages
        rounds = dv.converge()
        loop_seen = False
        dv2 = DistanceVectorNetwork(Topology.from_edges([("A", "B", 1), ("B", "C", 1)]), mode)
        dv2.converge()
        dv2.topo.remove_link("B", "C")
        for _ in range(rounds + 1):
            dv2.step()
            path, status = trace_path(lambda r, d: dv2.table[r].get(d, (16, None))[1]
                                      if dv2.table[r].get(d, (16, None))[0] < 16 else None, "A", "C")
            loop_seen |= status == "loop"
        out[mode] = {"rounds_to_converge": rounds, "messages": dv.messages - msgs, "transient_loop": loop_seen}
    return out


def triangle_failure():
    """Three routers in a loop with a stub: split horizon alone is known to fail here."""
    out = {}
    for mode in ("plain", "split_horizon", "poisoned_reverse"):
        t = Topology.from_edges([("A", "B", 1), ("B", "C", 1), ("A", "C", 1), ("C", "D", 1)])
        dv = DistanceVectorNetwork(t, mode)
        dv.converge()
        t.remove_link("C", "D")
        out[mode] = {"rounds_to_converge": dv.converge()}
    return out


def _connected_without(t, a, b) -> bool:
    c = t.copy()
    c.remove_link(a, b)
    seen, stack = {a}, [a]
    while stack:
        for n in c.neighbours(stack.pop()):
            if n not in seen:
                seen.add(n)
                stack.append(n)
    return len(seen) == len(c.routers)


def random_networks(n_networks=30, size=20, extra=15):
    rows = []
    for seed in range(n_networks):
        t = Topology.random(size, extra, seed=seed)
        ls = LinkStateNetwork(t.copy()).converge()
        # RIP's infinity of 16 caps path cost; random costs up to 10 need a larger limit
        dv = DistanceVectorNetwork(t.copy(), "poisoned_reverse", infinity=1000)
        dv_rounds = dv.converge()
        agree = all(ls.table(r)[d][1] == dv.routes(r)[d][1] for r in t.routers for d in ls.table(r))
        # fail the cheapest link whose removal keeps the network connected
        candidates = sorted(((t.links[a][b], a, b) for a in t.routers for b in t.neighbours(a) if a < b))
        _, a, b = next(e for e in candidates if _connected_without(t, e[1], e[2]))
        for net in (ls, dv):
            net.topo.remove_link(a, b)
        ls_msgs = ls.link_changed(a, b)
        dv_msgs0 = dv.messages
        dv_fail_rounds = dv.converge()
        rows.append({"ls_initial_messages": ls.messages - ls_msgs, "dv_initial_rounds": dv_rounds,
                     "routes_agree": agree, "ls_failure_messages": ls_msgs,
                     "dv_failure_rounds": dv_fail_rounds, "dv_failure_messages": dv.messages - dv_msgs0})
    keys = [k for k in rows[0] if k != "routes_agree"]
    return {"networks": n_networks, "routers": size, "links": size - 1 + extra,
            "all_routes_agree": all(r["routes_agree"] for r in rows),
            **{f"mean_{k}": round(statistics.mean(r[k] for r in rows), 1) for k in keys}}


def textbook():
    t = Topology.load(ROOT / "topologies" / "textbook.json")
    return {"u": LinkStateNetwork(t).converge().table("u")}


def main(out="results"):
    res = {"textbook_routes_from_u": textbook(), "count_to_infinity_chain": count_to_infinity(),
           "triangle_with_stub": triangle_failure(), "random_networks": random_networks()}
    Path(out).mkdir(exist_ok=True)
    Path(out, "experiments.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
