# AI Dungeon Architect | U0-HW-13 Final Agent Project

AI Dungeon Architect generates and revises seven-room roguelike dungeon proposals for an independent Godot developer. It seeks navigable room layouts and better scores for route variety, enemy placement, and dungeon pacing. The Python agent runs offline and exports layouts for inspection.

## Setup and reproduction

Run from the repository root with Python 3.10 or newer. The agent, tests, and final evaluator use the standard library. The recorded environment used CPython 3.14.7 on Windows 11.

```powershell
python --version
python architect.py --case supported --seed 42 --steps 400 --grid-size 28 --output result.json
python architect.py --case disconnected --seed 42 --steps 120 --grid-size 28 --output result.json
python -m unittest -v
python -m final_evaluation.run
```

The last command regenerates the final artifacts and runs the tests again into a retained log. It returns exit code 1 for the recorded suite because two runs missed their predeclared quality-improvement goal. Inspect the [evaluation log](final_evaluation/evaluation.log) and [test log](final_evaluation/test.log) for the separate results. The original `vertical_slice.py` CLI alias still works. The [HW-12 runner and nine configurations](README_HW12.md) and the [HW-11 baseline](baseline/README.md) remain available.

## PEAS and agent architecture

| PEAS element | Implementation |
|---|---|
| Performance | Room and graph navigability, route length, geometry, enemy placement, map pacing, and search effort |
| Environment | Seven nodes in an undirected graph, with one start, four enemy rooms, one treasure room, and one miniboss room. Each room has its own discrete floor, door, wall, and enemy coordinates. |
| Actuators | Toggle obstacles or optional graph edges, move or retype an enemy, swap treasure and enemy room roles, regenerate a footprint and sometimes its dimensions, and accept or reject proposed mutations |
| Sensors | Tile and enemy occupancy, shape and dimensions, room path results, graph reachability and distances, and the heuristic scores |

```mermaid
flowchart LR
    I["Seed, fixture, canvas cap, budget"] --> V["Validate inputs"]
    V --> G["Generate initial dungeon"]
    G --> F["BFS over existing and addable edges"]
    F -->|Structurally possible| S["Current state and best-so-far"]
    S --> M["Propose a mutation"]
    M --> B["Room and graph BFS + heuristic scoring"]
    B --> A["Annealing decision and best-state update"]
    A -->|Budget remains| S
    A -->|Budget spent| O["Return best state and evidence"]
    F -->|Required node unreachable| O
    V -->|Invalid input| O
```

The agent keeps the current and best dungeon, a seeded random generator, decision counters, and a cache keyed by equivalent layout states. BFS finds a shortest four-neighbor tile path from entry to exit in each room and counts nodes reachable from the start in the room graph. A candidate must pass both checks to receive a nonzero playable score. On the graph precheck, BFS uses the union of existing and addable edges to identify nodes that permitted mutations can never reach.

The heuristic weights room quality at 72% and map quality at 28%. It rewards route length near a target, obstacle density, footprint variety, enemy placement proxies, treasure branching, and progression toward the miniboss. Simulated annealing accepts changed states with higher or equal search energy and accepts lower-energy states with probability `exp(delta / temperature)`. The temperature falls across the budget. For unplayable layouts the energy penalizes missing room paths and unreachable nodes, giving partial repairs a search signal. Equivalent layouts reuse scores, true no-ops are skipped, and the best observed state is retained independently of the current state.

## Inputs, outputs, and terminal behavior

Use an integer seed, a budget of 1–10,000 proposals, and a canvas cap of 16–64 (default 28). Cases are `supported`, `blocked`, `disconnected`, `impossible`, and `unsupported`. The last case exercises input rejection. The disconnected fixture isolates room 4 while retaining addable links that can repair it.

| Status | Reason | CLI exit |
|---|---|---:|
| `SUCCESS` | `budget_exhausted_with_playable_design` | 0 |
| `UNPLAYABLE` | `structurally_unreachable_under_allowed_edges` or `budget_exhausted_without_playable_design` | 1 |
| `INVALID_INPUT` | `seed_must_be_an_integer`, `steps_must_be_1_to_10000`, `grid_size_must_be_16_to_64`, `unknown_case`, or `unsupported_requested_environment` | 2 |

`--output` writes JSON with the configuration, status and reason, scores and navigability, initial and best layouts, mutation counters, runtime, and per-step proposals and decisions. Room records include floor, interior and boundary walls, typed enemies, dimensions, shape, and door coordinates. The CLI prints a summary and ASCII room samples. Supply `--trace trace.txt` for a readable decision log. An unplayable result includes its best diagnostic layout. Invalid input yields null layouts and scores, with zero evaluations. Fixed seeds reproduce decisions in the recorded Python environment. Runtime includes validation, generation, search and result construction, with disk output outside the timer.

## Final evaluation

| Metric | Observed |
|---|---:|
| Automated tests passed | 21/21 |
| Generation cases returning playable layouts | 12/13 (92.3%) |
| Generation cases meeting the full task goal | 10/13 (76.9%) |
| Expected failure outcomes handled correctly | 8/8 (100%) |
| All task goals met | 17/20 (85.0%) |
| Predeclared expectations met | 18/20 (90.0%) |

The full generation goal included a strict score increase. Seed 7 and seed −17 at 120 steps stayed playable and tied their starting scores. The one-step blocked case stayed at 6/7 navigable rooms. At 400 steps with the same seed and canvas cap, room 0 recovered at proposal 47 and the final score reached 0.8762. Both repairable disconnected cases reached all seven nodes. Both impossible cases stopped after one diagnostic evaluation and zero mutations.

Across the 15 scored cases, mean heuristic quality rose from 0.4393 to 0.6897, a mean absolute gain of 0.2503. Mean relative gain was 4.70% across the eight nonzero starts. Across all 20 cases, mean runtime was 0.4954 s and mean score evaluations were 99.85. These mixed-case means include expected failures. See the [case definitions](final_evaluation/cases.json), [CSV](final_evaluation/summary.csv), [JSON summary](final_evaluation/summary.json), [raw results](final_evaluation/raw/), [traces](final_evaluation/traces/), and [final report evidence](FINAL_REPORT_EVIDENCE.md).

## Design deviations, limitations, and recommendation

The original design used fixed 9×9 rooms. The retained agent samples rectangular bounds and six footprints (rectangle, L, T, cross, chambers, cavern), exports explicit floor and perimeter coordinates, and adds a shape mutation. The seven-node graph still uses a template with three optional links. Tile BFS checks a single entry-to-exit route in each room, and graph edges have no verified mapping to physical door transitions. Enemies are placement markers for scoring. Combat, damage, health loss, miniboss mechanics, and Godot imports and gameplay remain unverified or unimplemented. The focused 20-case suite compares starting and best states and exercises terminal behavior. The original three-way comparison with unfiltered and reject-and-resample generators across at least 30 seeds remains outstanding.

**Revise before gameplay deployment.** Use the Python agent for candidate generation and manual design review. BFS and the recorded traces support that use. Human fairness, combat beatability, and in-engine traversability require separate validation before shipping generated layouts.
