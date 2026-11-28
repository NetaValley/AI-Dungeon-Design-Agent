# HW-12: refinement and evaluation

## Change and motivation
The committed HW-11 baseline (`0b1c283de73cd5942c47b8a9129657ee5f81c8b5`) used fixed 9x9 grids. Its retained `baseline/summary.csv` reports 400 proposals and 396 score evaluations on the isolated-start case, with zero quality throughout. The uploaded working copy already had variable room geometry (16-64 maximum canvas, default 28, six shape types). We retain the exact committed source in `evaluation/architect_hw11.py` and the uploaded pre-refinement source in `evaluation/architect_precheck_baseline.py`. The latter isolates the effect of the new check: same room generation, scoring, action space, seeds and budgets.

`graph_feasibility` performs BFS on the union of initial and all addable edges. Since only optional edges can be toggled, no reachable candidate can have an edge outside that union. If any required node is missing, `run_case` performs only one initial diagnostic score evaluation and returns `UNPLAYABLE` with `structurally_unreachable_under_allowed_edges`; otherwise the original search is unchanged. This is a necessary graph condition, not proof of tile-level or combat feasibility. The JSON includes the maximal edges and reachable/unreachable nodes. The old CLI, status codes and Godot JSON fields remain.

## Reproduce
Python 3.10+; standard library only for agent and tests. Tested with Python 3.13.5 on Linux.

```powershell
python -m unittest -v
python evaluate.py
python architect.py --case impossible --seed 42 --steps 400 --grid-size 28 --output impossible.json --trace impossible.txt
python architect.py --case blocked --seed 42 --steps 400 --grid-size 28 --output result.json --trace blocked.txt
```

The exact evaluation command is `python evaluate.py`. `evaluation/cases.json` contains arrays in the order `[id, case, seed, steps, grid_size, expected_status]`. `evaluation/comparison.csv` holds both versions; `evaluation/results/` retains complete JSON and text traces; `evaluation/run.log`, `environment.txt`, and `test.log` document execution. The retained HW-11 evidence is in `baseline/`; do not overwrite it by running `measure_baseline.py` from the revised working directory. Timing varies across runs and platforms. For repeatable decisions, run both versions on the same Python version; the paired evaluator uses identical configuration for both.

## Success criteria and interpretation
A supported case must end with seven graph-reachable rooms, seven individually navigable rooms, and an improved score. The blocked case must additionally begin unplayable. Impossible fixtures should return UNPLAYABLE with graph disconnection; unsupported fixtures should return INVALID_INPUT without scoring. The one-step blocked case has a genuine generation goal (repair), not an expected rejection; failure is counted as unmet. Score is the unchanged precheck objective (0-1, higher better), weighted room (72%) and map (28%) quality, zero for unplayable. It is a heuristic, not an empirical fairness measure. Mutations and uncached evaluations (including the initial one) measure effort, lower is better for equally correct outcomes. Elapsed seconds are single wall-clock samples, not a benchmark distribution. First playable is the first proposed candidate (not necessarily the first initial playable state).

Both versions met 8/9 task goals; generated playable dungeons on 5/6 generation tasks. The impossible cases used 397 and 394 baseline evaluations versus one each revised. The other seven cases produced identical result objects after removing elapsed time and the new feasibility field. All 17 tests passed after updating obsolete fixed-grid assumptions and adding regression tests. The actual failure is the one-step blocked case, not the correctly rejected cases. See report for evidence and provisional recommendation.

## Submission
Review the changes, commit and push the updated files to your original repository. Do not commit credentials, generated caches, or private data. Generate the final report after committing the code and evidence:

```powershell
python -m pip install weasyprint
python make_evaluation_report.py
```

The report script reads the current Git HEAD and the retained comparison, creates `terwilliger-rayden-project-evaluation.pdf`, and does not rerun the agent. It can also create a draft with `--draft`. PDF generation may require WeasyPrint platform dependencies; the HTML source is retained as a fallback for printing to PDF. Verify the actual submitted hash and push status before uploading to Canvas. The supplied draft is not evidence of a submitted commit.
