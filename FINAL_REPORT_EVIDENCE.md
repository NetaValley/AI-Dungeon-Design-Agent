# U0-HW-13 Final Agent Project Evidence

## Problem, stakeholder, and environment

An independent Godot developer needs seven-room roguelike dungeon proposals with usable routes, differentiated rooms, and sensible enemy and reward placement. The Python agent searches discrete room tiles and an undirected dungeon graph. The graph contains one start, four enemy rooms, one treasure room, and one miniboss room.

| PEAS element | Final implementation |
|---|---|
| Performance | Entrance-to-exit reachability, start-node graph reachability, a weighted design score, and bounded search effort |
| Environment | Seeded seven-room graph with variable room dimensions, six footprint types, doors, obstacles, and typed enemy placements |
| Actuators | Toggle a wall or optional edge, move or retype an enemy, exchange treasure and enemy room roles, reshape a room, and accept or reject a candidate |
| Sensors | Floor and occupancy, enemy types and positions, room paths, graph distances and reachability, and heuristic metrics |

## Strategy, agent interaction, and audit

```mermaid
flowchart LR
    C["Seed, fixture, budget, size cap"] --> V["Validate"]
    V --> G["Procedural generator"]
    G --> F["Graph feasibility on all addable edges"]
    F --> S["Current and best states"]
    S --> P["Copy and mutate current state"]
    P --> B["Tile BFS, graph BFS, and weighted score"]
    B --> A["Simulated annealing decision"]
    A -->|More steps| S
    A -->|Budget used| O["Best layout and terminal evidence"]
    F -->|Impossible| O
    V -->|Invalid| O
```

A seed controls generation, proposals, and acceptance draws. Room BFS computes shortest four-neighbor entry-to-exit paths over floor minus obstacles. Graph BFS checks reachability from the start and supplies distances for pacing. The graph precheck can eliminate configurations that remain disconnected even with all permitted links added. A structurally possible case proceeds to search because the graph check only establishes a necessary condition.

The strategy is the approved simulated annealing over generated states. A candidate's reported score combines room quality (72%) and map quality (28%) when it passes both BFS checks. Otherwise it scores zero and receives a negative search energy based on the number of missing paths and nodes. Changed proposals with equal or higher energy are accepted. Lower-energy proposals are accepted with probability `exp(delta / temperature)` as temperature falls. The loop retains the best state, current state and percepts, RNG, evaluation cache, counters, and a decision trace. Each search is bounded by the requested number of proposals. The API and CLI return terminal status and reason, plus a diagnostic design when the input produced one.

The audit found that a direct generator caller could lose the canvas cap during resizing, legacy 9?9 rooms could fail on larger shape routines, and enemy actions could sample an empty list. The fixes preserve the generator cap internally, upgrade a legacy room's dimensions when reshaping, and treat empty enemy actions as no-ops. Regression tests cover each fix. A repairable graph fixture additionally checks actual edge repair after passing structural precheck. All nine retained HW-12 revised results matched a fresh in-memory replay after removing elapsed time and normalizing JSON types.

## Reproduction and artifacts

From the repository root with Python 3.10 or newer, run:

```powershell
python --version
python architect.py --case supported --seed 42 --steps 400 --grid-size 28 --output result.json
python architect.py --case blocked --seed 42 --steps 400 --grid-size 28 --output result.json --trace blocked-final.txt
python -m unittest -v
python -m final_evaluation.run
```

The final command runs all 20 cases and reruns the tests. It refreshes the raw JSON, representative traces, CSV and JSON summaries, run log, test log, and environment record under `final_evaluation/`. Exit code 1 records the missed predeclared quality goals. The recorded test subprocess exited 0 with 21 tests passed. The environment was CPython 3.14.7 on Windows 11. Reproduction uses the standard library.

- [Case configurations and predeclared outcomes](final_evaluation/cases.json)
- [Result CSV](final_evaluation/summary.csv) and [JSON with aggregates](final_evaluation/summary.json)
- [Raw results](final_evaluation/raw/) and [representative traces](final_evaluation/traces/)
- [Evaluation log](final_evaluation/evaluation.log), [test log](final_evaluation/test.log), and [environment](final_evaluation/environment.txt)
- [HW-12](README_HW12.md), [HW-11](VERTICAL_SLICE_REPORT.md), and [original design](terwilliger-rayden-project-definition.pdf)

## Evaluation criteria and results

A generation task requires a playable design and a strict heuristic gain. Ordinary cases must start playable and repair cases must start unplayable. The one-step blocked case still has a generation goal, and its predeclared terminal expectation is safe budget exhaustion. Structural failure requires a disconnected graph under the maximal edge set, zero mutations, and one diagnostic evaluation. Invalid-input handling requires the expected status and reason, zero search or scoring work, and a null layout.

Room and graph columns show initial and final counts out of seven. Delta is final minus initial quality. Percent gain is delta divided by initial quality, multiplied by 100. A dash denotes an unavailable metric, including a percentage at zero initial score. Runtime measures the agent call in seconds and excludes disk writes.

| Case | Terminal status | Task met | Initial | Final | Delta | Gain % | Rooms | Graph | Tried | Accepted | Evaluations | Seconds |
|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| normal-42 | SUCCESS | Yes | 0.8216 | 0.8746 | 0.0530 | 6.45 | 7 ? 7 | 7 ? 7 | 120 | 101 | 121 | 0.422651 |
| normal-7 | SUCCESS | No | 0.8270 | 0.8270 | 0.0000 | 0.00 | 7 ? 7 | 7 ? 7 | 120 | 118 | 120 | 0.409029 |
| normal-123 | SUCCESS | Yes | 0.8164 | 0.8731 | 0.0566 | 6.94 | 7 ? 7 | 7 ? 7 | 120 | 103 | 120 | 0.433115 |
| normal-negative | SUCCESS | No | 0.8372 | 0.8372 | 0.0000 | 0.00 | 7 ? 7 | 7 ? 7 | 120 | 114 | 119 | 0.372475 |
| grid-16 | SUCCESS | Yes | 0.8083 | 0.8662 | 0.0579 | 7.16 | 7 ? 7 | 7 ? 7 | 120 | 97 | 120 | 0.196493 |
| grid-23 | SUCCESS | Yes | 0.8293 | 0.8768 | 0.0475 | 5.72 | 7 ? 7 | 7 ? 7 | 120 | 106 | 120 | 0.304006 |
| grid-40 | SUCCESS | Yes | 0.8376 | 0.8620 | 0.0244 | 2.92 | 7 ? 7 | 7 ? 7 | 120 | 107 | 121 | 1.099982 |
| grid-64 | SUCCESS | Yes | 0.8122 | 0.8808 | 0.0686 | 8.45 | 7 ? 7 | 7 ? 7 | 120 | 106 | 119 | 2.295500 |
| blocked-42-budget-1 | UNPLAYABLE | No | 0.0000 | 0.0000 | 0.0000 | ? | 6 ? 6 | 7 ? 7 | 1 | 1 | 2 | 0.013352 |
| blocked-42-budget-400 | SUCCESS | Yes | 0.0000 | 0.8762 | 0.8762 | ? | 6 ? 7 | 7 ? 7 | 400 | 340 | 398 | 1.836556 |
| blocked-7-grid-16 | SUCCESS | Yes | 0.0000 | 0.8897 | 0.8897 | ? | 6 ? 7 | 7 ? 7 | 400 | 328 | 394 | 1.111967 |
| disconnected-42 | SUCCESS | Yes | 0.0000 | 0.8700 | 0.8700 | ? | 7 ? 7 | 6 ? 7 | 120 | 95 | 121 | 0.569240 |
| disconnected-123 | SUCCESS | Yes | 0.0000 | 0.8112 | 0.8112 | ? | 7 ? 7 | 6 ? 7 | 120 | 106 | 120 | 0.830164 |
| isolated-start-42 | UNPLAYABLE | Yes | 0.0000 | 0.0000 | 0.0000 | ? | 7 ? 7 | 1 ? 1 | 0 | 0 | 1 | 0.009120 |
| isolated-start-7 | UNPLAYABLE | Yes | 0.0000 | 0.0000 | 0.0000 | ? | 7 ? 7 | 1 ? 1 | 0 | 0 | 1 | 0.004602 |
| unsupported-environment | INVALID_INPUT | Yes | ? | ? | ? | ? | ? | ? | 0 | 0 | 0 | 0.000007 |
| unknown-environment | INVALID_INPUT | Yes | ? | ? | ? | ? | ? | ? | 0 | 0 | 0 | 0.000007 |
| malformed-seed | INVALID_INPUT | Yes | ? | ? | ? | ? | ? | ? | 0 | 0 | 0 | 0.000011 |
| zero-budget | INVALID_INPUT | Yes | ? | ? | ? | ? | ? | ? | 0 | 0 | 0 | 0.000008 |
| oversized-grid | INVALID_INPUT | Yes | ? | ? | ? | ? | ? | ? | 0 | 0 | 0 | 0.000009 |

| Rate | Count | Rate |
|---|---:|---:|
| Playable generation | 12/13 | 92.3% |
| Full generation task goal | 10/13 | 76.9% |
| Correct expected failure handling | 8/8 | 100.0% |
| All task goals | 17/20 | 85.0% |
| Predeclared terminal and outcome expectations | 18/20 | 90.0% |

Both generation rates use all 13 generation attempts. Failure handling uses two structurally impossible, five invalid-input, and one budget-exhaustion case. The budget case contributes to both denominators because it missed its generation goal and handled that failure correctly. All-task and expectation rates each use all 20 cases.

| Measurement | Cases | Mean | Population SD | Min | Max |
|---|---:|---:|---:|---:|---:|
| Initial score | 15 | 0.439310 | 0.411005 | 0.000000 | 0.837582 |
| Final score | 15 | 0.689651 | 0.345436 | 0.000000 | 0.889659 |
| Absolute gain | 15 | 0.250341 | 0.369787 | 0.000000 | 0.889659 |
| Percent gain | 8 | 4.704082 | 3.093242 | 0.000000 | 8.447501 |
| Initial rooms | 15 | 6.800000 | 0.400000 | 6.000000 | 7.000000 |
| Final rooms | 15 | 6.933333 | 0.249444 | 6.000000 | 7.000000 |
| Initial graph | 15 | 6.066667 | 2.015496 | 1.000000 | 7.000000 |
| Final graph | 15 | 6.200000 | 2.039608 | 1.000000 | 7.000000 |
| Attempted | 20 | 100.050000 | 114.847932 | 0.000000 | 400.000000 |
| Accepted | 20 | 86.100000 | 96.499171 | 0.000000 | 340.000000 |
| Evaluations | 20 | 99.850000 | 113.686092 | 0.000000 | 398.000000 |
| Seconds | 20 | 0.495415 | 0.632327 | 0.000007 | 2.295500 |

Score and reachability statistics use 15 cases that produced a dungeon, including impossible and budget cases. Percentage gain uses the eight nonzero initial scores. Effort and time use all 20 cases, including validation-only and infeasibility cases. Timings are single observations per case. Full precision, exact reasons for every outcome, and first-playable steps are in the summaries.

## Representative executions

- **Room repair succeeded.** With seed 42, a 400-proposal budget, and a cap of 28, proposal 47 reshaped room 0 from cavern to L and was accepted at 0.8175, the first state with both BFS counts at seven. Search returned 0.8762. [Blocked repair trace](final_evaluation/traces/blocked-42-budget-400.txt)
- **Graph repair succeeded.** With seed 42, proposal 21 added edge (4, 5) and was accepted, reaching room 4 from the start for the first time. The final BFS counts were seven and the final score was 0.8700. [Disconnected repair trace](final_evaluation/traces/disconnected-42.txt)
- **Budget exhausted.** With the same blocked seed and size cap, the sole proposal retyped an enemy in room 2. It was accepted at equal energy and left the room BFS count at six. The agent returned `UNPLAYABLE` with `budget_exhausted_without_playable_design` and a diagnostic layout. [One-step trace](final_evaluation/traces/blocked-42-budget-1.txt)
- **Heuristic goal missed.** Supported seeds 7 and ?17 each completed 120 proposals with both BFS counts at seven. Their starting and final scores tied. [Case results](final_evaluation/summary.csv)
- **Structural impossibility and unsupported input.** Isolating the start left six required nodes unreachable even with every addable link, so the agent returned `UNPLAYABLE` after one evaluation and zero mutations. The unsupported environment returned `INVALID_INPUT` with no dungeon and zero evaluations. [Structural trace](final_evaluation/traces/isolated-start-42.txt) and [validation trace](final_evaluation/traces/unsupported-environment.txt)

## Deviations, risks, and recommendation

The project moved from fixed 9?9 tile arrays to per-room variable sizes and shapes, with explicit floor and boundary tiles and a shape mutation. Geometry changes also led to width-scaled route scoring and a footprint quality term. The graph remains a fixed template for generation with three optional links and no verified mapping to inter-room Godot doors. The original plan called for a three-way random versus reject-and-resample versus annealing comparison across at least 30 seeds. This milestone instead records a focused 20-case initial-versus-best and terminal-behavior suite. Limited combat simulation, health-loss measurements, and in-engine testing remain outstanding.

Tile BFS verifies one route through each modeled room and ignores enemy encounters. Graph BFS checks abstract edges. The hand-weighted objective rewards enemy spacing, type mix, distance from entry, and other proxies. These observations establish Python-agent behavior and leave human gameplay fairness, combat beatability, Godot import, and in-engine traversal unverified. Single-run timings and the limited set of layouts also constrain generalization.

**Recommendation: revise before production integration.** Use the agent offline to generate candidate layouts for designer review. The BFS evidence and successful repairs support that workflow, while the exhausted case and two quality ties show that the budget gives no uniform quality guarantee. Verify door transitions and collision in Godot, implement and test combat behavior, and compare the procedural alternatives before relying on generated layouts in gameplay.
