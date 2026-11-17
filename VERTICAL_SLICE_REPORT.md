# U0-HW-11 vertical slice report

## Implementation

The classical AI agent in `architect.py` extends HW-10's seeded generator, seven-room dungeon graph, 9×9 tile grids, BFS, room scoring, and simulated annealing. At each iteration it observes the current design, proposes a wall, enemy, room-type, or optional edge change, and evaluates the candidate. The Metropolis decision updates the current design while the best observed state is retained. A design succeeds only when graph BFS reaches every room and tile BFS finds an entrance-to-exit path in every room.

HW-11 adds repair-biased wall proposals, route-based graph scoring, explicit terminal statuses, structured decision evidence, and evaluation reuse for repeated states. It preserves the original command and result fields used by the HW-10 reporting helper. `vertical_slice.py` forwards to the integrated CLI, `measure_baseline.py` reproduces the evidence, and `tests/` adds agent tests while `test_architect.py` retains all three HW-10 tests. `README.md` documents the architecture, interface, scores, and limitations. `baseline/` contains the exact configurations, JSON, full and selected text traces, and the CSV summary.

## Setup, tests, and reproduction

Use Python 3.10 or newer. No dependency installation is required for the agent or its tests.

```powershell
python --version
python -m unittest -v
python architect.py --seed 42 --steps 400 --output result.json
python architect.py --case blocked --seed 42 --steps 400 --output blocked.json --trace blocked.txt
python measure_baseline.py
```

All 15 tests passed offline under Python 3.14.7, including all three original HW-10 tests. The legacy command and HW-11 alias both ran successfully. The five retained baselines were rerun and matched their recorded JSON decisions and dungeon layouts after excluding elapsed time. Every initial and final design in the retained JSON was independently rescored and checked with BFS. Individual case commands are recorded in [baseline/README.md](baseline/README.md).

## Actual baseline measurements

All cases requested 400 steps and a 9×9 grid. For normal cases, the task condition was a playable design with an improved score. For the blocked case, it was a transition from blocked to playable. The impossible and unsupported cases were expected to return their distinct failure statuses.

| Case | Seed | Status | Condition met | Initial | Best | Gain | Final playable | Accepted / attempted | Evaluations | Seconds |
|---|---:|---|---|---:|---:|---:|---|---:|---:|---:|
| Normal | 42 | SUCCESS | Yes | 0.8439 | 0.9085 | +0.0646 | Yes | 325 / 400 | 395 | 0.214873 |
| Normal | 7 | SUCCESS | Yes | 0.8603 | 0.8946 | +0.0343 | Yes | 350 / 400 | 389 | 0.198534 |
| Blocked start | 42 | SUCCESS | Yes | 0.0000 | 0.9073 | +0.9073 | Yes | 317 / 400 | 396 | 0.197024 |
| Isolated start | 42 | UNPLAYABLE | Yes | 0.0000 | 0.0000 | 0.0000 | No | 399 / 400 | 396 | 0.211907 |
| Unsupported environment | 42 | INVALID_INPUT | Yes | — | — | — | — | 0 / 0 | 0 | 0.000004 |

Evaluations count the initial state plus uncached candidates. The cache reused 6, 12, 5, and 5 evaluations across the four search cases respectively. Their score-neutral proposal counts were 64, 62, 70, and 400. The isolated-start case had one proposal that changed its annealing value while its reported score stayed at zero. Full precision and counters are in [baseline/summary.csv](baseline/summary.csv).

## Selected execution evidence

```text
Normal seed 42, step 3
Optional edge (2, 4) added | accepted | candidate=0.8509 | BFS 7/7 rooms, graph 7/7 | cached

Normal seed 42, step 10
Room 6 enemy type bird -> snake | rejected | candidate=0.8381 current=0.8446 best=0.8535

Blocked seed 42, step 18
Room 0 wall (4, 7) removed | accepted | candidate=0.8479 | BFS 7/7 rooms, graph 7/7

Isolated start, step 372
Room 2 wall (8, 5) added | rejected | candidate=0.0000 | BFS 6/7 rooms, graph 1/7

Unsupported environment
INVALID_INPUT | unsupported_requested_environment | zero evaluations
```

See [baseline/selected_traces.md](baseline/selected_traces.md) for original trace lines.

## Limits and next checkpoint

Fairness uses layout proxies. The model has no combat, player simulation, or graph-linked doors. Generation uses a fixed grid and graph template, and the CLI accepts seeded generation and built-in scenarios. The isolated-start fixture reached only one graph node for the full run and spent 396 evaluations on states with a zero reported score. At the next checkpoint, check connectivity on the union of current and addable edges before annealing. If that union cannot connect all seven nodes, return `UNPLAYABLE` with the reachability evidence. Benchmark that check against both fixtures to confirm that the impossible case exits early and the repairable case still reaches a playable design.

## Submission

No commit or push was made. If the course submission requires a commit hash, use the hash from the eventual HW-11 submission commit. This report documents the local run.
