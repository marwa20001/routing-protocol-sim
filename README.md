# Routing Protocol Simulator

A simulator of the two families of interior routing protocols: **link-state** (OSPF-style flooding plus Dijkstra) and **distance-vector** (RIP-style Bellman-Ford, with split horizon and poisoned reverse). It reproduces the classic behaviours taught in networking courses, including **count-to-infinity** and the case where split horizon is not enough, and compares convergence cost on random networks.

Standard library only (networkx is used in tests as an independent reference).

## How it works

**Link-state** (`routing/link_state.py`)

* Each router originates a link-state advertisement (LSA) with a sequence number and floods it; a router forwards an LSA to every neighbour except the sender, only if it is newer than the copy it holds.
* Each router builds the network graph from its database, keeping a link only if both ends report it (two-way check, as OSPF does), then runs Dijkstra to get first hop and cost to every destination.
* On a link change, the two routers at the ends re-flood, and every message is counted.

**Distance-vector** (`routing/distance_vector.py`)

* Synchronous rounds: every router sends its vector to each neighbour and recomputes Bellman-Ford routes from what it received.
* Modes: `plain`, `split_horizon` (do not advertise a route back to where it came from) and `poisoned_reverse` (advertise it back as unreachable). Infinity is 16, as in RIP.
* `trace_path` follows next hops packet by packet and reports `ok`, `unreachable` or `loop`.

## Results

`python -m routing.experiments`

**Textbook network** (the six-router `u v w x y z` example from Kurose and Ross): routes from `u` are v 2 (direct), x 1, y 2, w 3 and z 4, all via x, matching the textbook solution.

**Count to infinity**: chain A - B - C, then the B - C link fails.

| Mode | Rounds until stable | Messages | Packets looped meanwhile |
|---|---|---|---|
| Plain distance vector | 16 | 34 | yes (A and B bounce traffic for C) |
| Split horizon | 2 | 6 | no |
| Poisoned reverse | 3 | 8 | no |

**Where split horizon fails**: triangle A - B - C with a stub D behind C, then C - D fails. Plain, split horizon and poisoned reverse all take **15 to 16 rounds**: with a loop of three routers, each learns the bad route from a different neighbour, so neither fix applies. This is why RIP keeps a small infinity and why link-state protocols are preferred in larger networks.

**Random networks** (30 networks, 20 routers, 34 links, link costs 1 to 10):

| | Link-state | Distance-vector (poisoned reverse) |
|---|---|---|
| Initial convergence | 980 LSA messages (flooding) | 5.9 rounds |
| After one link fails | 94 messages | 6.4 rounds, 488 vector messages |
| Same path costs at every router | yes, in all 30 networks | |

Link-state pays a large one-time flooding cost but reacts to a failure with few messages; distance-vector exchanges whole tables every round. (RIP's infinity of 16 was raised to 1,000 for these networks, because paths with costs up to 10 per link easily exceed 16.)

Full output: [`results/experiments.json`](results/experiments.json).

## Tests

```bash
pip install -r requirements-dev.txt pytest
pytest -q     # 16 tests
```

Dijkstra is checked against networkx on random graphs; link-state and distance-vector must agree on every route cost; all routers must hold identical databases after flooding; the textbook routes, the failure reroute, count-to-infinity, the triangle case, loop detection and input validation are each tested.

## Use your own topology

```json
{"links": [["R1", "R2", 10], ["R2", "R3", 5], ["R1", "R3", 20]]}
```

```python
from routing.topology import Topology
from routing.link_state import LinkStateNetwork

net = LinkStateNetwork(Topology.load("my_net.json")).converge()
print(net.table("R1"))   # {destination: (next_hop, cost)}
```

## Limitations

* Rounds are synchronous and messages are never lost; real protocols use timers, hold-downs and triggered updates.
* No areas, external routes or equal-cost multipath.

## License

MIT
