# AI Dungeon Architect | U0-HW-11

A classical AI agent that generates and optimizes seven-room roguelike dungeons with simulated annealing. It runs offline with the Python standard library.

## Setup and commands

From the repository root, use Python 3.10 or newer. No installation step is required.

```powershell
python --version
python -m unittest -v
python architect.py --seed 42 --steps 400 --output result.json
python architect.py --case blocked --seed 42 --steps 400 --output blocked.json --trace blocked.txt
python measure_baseline.py
```

See [baseline reproduction](baseline/README.md) for every fixed configuration and [the submission report](VERTICAL_SLICE_REPORT.md) for measured results.

## Environment, agent, and decision policy

The original environment has one start, four enemy rooms, one treasure, and one miniboss room. Each room is a 9×9 grid with an entrance at (0, 4), an exit at (8, 4), walls, and typed snake and bird placements. A seven-node undirected graph connects the rooms. The seed controls generation, mutation proposals, and annealing draws. Each run pins the grid and selects a generated or fixture-modified initial dungeon.

The agent observes tile BFS outcomes and shortest-path lengths, graph BFS reachability and distances, enemy spacing and type diversity, distance from the spawn door, wall density, and room type. It can toggle a wall, move an enemy, switch an enemy's type, swap the treasure room with an enemy room, or toggle one of three optional graph edges. Door and occupied tiles are excluded from wall placement. When a room is blocked, half of wall proposals target removal in a randomly selected blocked room. All moves use the same mutation operators in all cases.

The objective weights room quality at 72% and map quality at 28%. Room quality retains HW-10's route interest, wall density, and enemy placement terms. Map quality uses treasure branching (25%), treasure access before the boss (25%), boss depth (20%), enemy pacing (15%), treasure detour (10%), and mean shortest-path distance between node pairs (5%). The detour is the extra graph distance required to visit treasure en route to the boss. The pair-distance term measures the change in access between rooms.

The agent evaluates candidates and always accepts improved or tied annealing values. It accepts a lower value with probability exp(delta / temperature), with temperature decreasing across the budget. It tracks the current state and the strongest observed candidate. Unplayable designs score zero in the reported objective. Their annealing value additionally decreases with each unreachable room path or graph node, so progress can guide repair before full playability. Equivalent states reuse their previous evaluation, and true no-ops are skipped. Changed states with tied evaluations remain eligible for exploration.

## Outcomes and evidence

| Status | Condition | Exit code |
|---|---|---:|
| SUCCESS | Every room has an entrance-to-exit BFS path, and every node is reachable from the start | 0 |
| UNPLAYABLE | The search budget ended without finding a state that meets both BFS requirements | 1 |
| INVALID_INPUT | The seed is malformed, the budget is outside 1–10,000, the grid size is unsupported, or the case is unknown or declared unsupported | 2 |

The console prints a summary, graph connections, and two ASCII room samples when a dungeon exists. The JSON at `--output` records the configuration, initial and returned state, scores, terminal reason, runtime, and every decision. Each decision includes mutation parameters and proposed effects, candidate BFS and quality metrics, temperature, acceptance probability and draw where applicable, current and best scores, evaluation cache use, and score or annealing ties. The action catalog appears at the result level. `--trace` writes a readable decision log. Fixed seeds reproduce decisions and layouts on the same Python runtime. Elapsed time varies by machine and run.

## Changes since U0-HW-10 and limitations

HW-11 uses the original generator, room and graph model, BFS implementation, rating scheme, renderers, and simulated annealing policy as its foundation. It adds explicit graph and tile playability, repair-aware proposals, route-sensitive graph terms, cached evaluations, terminal statuses, and full decision evidence. The original command and report-consumed JSON fields still work. `vertical_slice.py` forwards to the same CLI.

The score uses design proxies for fairness. Enemies do not block BFS or simulate combat, and the miniboss room uses regular enemies as placeholders. Room doors are independent of graph edges, the graph template and grid size are fixed, and the CLI accepts seeded generation and named fixtures. The impossible fixture consumes the full budget even though no action can restore its missing required edge. The bench covers five configurations with two normal seeds.
