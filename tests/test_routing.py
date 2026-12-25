from pathlib import Path

import networkx as nx
import pytest

from routing.distance_vector import DistanceVectorNetwork, trace_path
from routing.experiments import count_to_infinity, triangle_failure
from routing.link_state import LinkStateNetwork, dijkstra
from routing.topology import Topology

TEXTBOOK = Path(__file__).resolve().parents[1] / "topologies" / "textbook.json"


def to_nx(t):
    g = nx.Graph()
    for a, ns in t.links.items():
        for b, c in ns.items():
            g.add_edge(a, b, weight=c)
    return g


def test_textbook_routes_from_u():
    table = LinkStateNetwork(Topology.load(TEXTBOOK)).converge().table("u")
    assert {d: c for d, (_, c) in table.items()} == {"v": 2, "x": 1, "y": 2, "w": 3, "z": 4}
    assert table["z"][0] == "x" and table["w"][0] == "x"


@pytest.mark.parametrize("seed", range(5))
def test_dijkstra_matches_networkx(seed):
    t = Topology.random(25, 20, seed=seed)
    ref = nx.single_source_dijkstra_path_length(to_nx(t), "R0")
    dist, _ = dijkstra(t.links, "R0")
    assert dist == ref


@pytest.mark.parametrize("seed", range(5))
def test_link_state_and_distance_vector_agree(seed):
    t = Topology.random(15, 10, seed=seed)
    ls = LinkStateNetwork(t.copy()).converge()
    dv = DistanceVectorNetwork(t.copy(), "poisoned_reverse", infinity=1000)
    dv.converge()
    for r in t.routers:
        assert {d: c for d, (_, c) in ls.table(r).items()} == {d: c for d, (_, c) in dv.routes(r).items()}


def test_every_router_has_same_lsdb_and_reacts_to_failure():
    t = Topology.load(TEXTBOOK)
    ls = LinkStateNetwork(t).converge()
    dbs = [{o: v for o, v in ls.lsdb[r].items()} for r in t.routers]
    assert all(db == dbs[0] for db in dbs)
    t.remove_link("x", "y")
    assert ls.link_changed("x", "y") > 0
    assert ls.table("u")["y"] == ("x", 5)  # u-x-w-y = 1 + 3 + 1


def test_count_to_infinity_and_fixes():
    res = count_to_infinity()
    assert res["plain"]["rounds_to_converge"] >= 14 and res["plain"]["transient_loop"]
    assert res["split_horizon"]["rounds_to_converge"] <= 3
    assert res["poisoned_reverse"]["rounds_to_converge"] <= 3


def test_split_horizon_cannot_fix_three_router_loops():
    res = triangle_failure()
    assert res["split_horizon"]["rounds_to_converge"] > 10


def test_trace_path():
    hops = {("A", "C"): "B", ("B", "C"): "C"}
    assert trace_path(lambda r, d: hops.get((r, d)), "A", "C") == (["A", "B", "C"], "ok")
    loop = {("A", "C"): "B", ("B", "C"): "A"}
    assert trace_path(lambda r, d: loop.get((r, d)), "A", "C")[1] == "loop"
    assert trace_path(lambda r, d: None, "A", "C")[1] == "unreachable"


def test_topology_validation():
    t = Topology()
    with pytest.raises(ValueError):
        t.add_link("A", "A")
    with pytest.raises(ValueError):
        t.add_link("A", "B", 0)
    with pytest.raises(KeyError):
        t.remove_link("A", "B")
    with pytest.raises(ValueError):
        DistanceVectorNetwork(Topology.from_edges([("A", "B", 1)]), mode="magic")
    r = Topology.random(10, 5, seed=1)
    assert sum(len(n) for n in r.links.values()) // 2 == 14
