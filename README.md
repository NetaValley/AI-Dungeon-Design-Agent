# AI Dungeon Architect — U0-HW-10 Proof of Concept

A standard-library Python prototype of an autonomous agent that designs and improves roguelike rooms **and** the connected dungeon map. It does not require Godot to run.

## Reproduce the evidence

Python 3.10 or newer:

```bash
python architect.py --seed 42 --steps 400 --output result.json
```

This prints the initial/final heuristic scores, map topology, room types, ASCII floor plans, and saves a JSON result. The committed `run_evidence.txt` and `result.json` are from that command.

### How it works

- 7-node dungeon graph, including one start, one treasure room, four enemy rooms, and one miniboss room.
- Each room is a 9×9 grid with entrance, exit, walls, and (in combat rooms) typed enemies (`snake`/`bird`).
- Breadth-first search checks walkability and route length. For equal movement costs it gives the same shortest path length as A*; use A* when adding terrain costs.
- A transparent **heuristic** scores enemy spacing, type diversity, spawn safety, target obstacle density, route interest, and enemy count.
- A separate map heuristic values a treasure side branch accessible before the boss, pre-boss enemy encounters, and a meaningful boss distance.
- Simulated annealing iteratively mutates room or map design, sometimes accepting a lower score to escape local maxima, and retains the best design.

## Core AI decision boundary

**Percepts:** map structure, room tiles, typed enemy positions, calculated quality scores.

**Actions:** modify wall placement, move or change an enemy, change treasure room position, toggle optional map connections, accept/reject candidates.

**Goal:** maximize the combined room/map score while keeping every room traversable.

**Terminal condition:** evaluation budget exhausted. Return the highest-scoring observed design.

## Caveats

- This is a **surrogate design metric**, not demonstrated player fairness. There is no combat simulation, damage model, actual miniboss combat, or human playtesting.
- Hallway interest is only approximated by shortest-path length; a short path in an open room is not necessarily a literal hallway.
- The topology uses a fixed core graph with a few optional edges; a fully general dungeon graph generator is future work.
- Current room layouts use one entry and exit, regardless of the number of graph neighbors. Door placement is not integrated into the map graph yet.
- The graph has separate miniboss *classification*, but its content uses two regular enemies as placeholders.
- Scores are chosen design weights; they are not validated empirical measurements. Current results show improved **self-defined score**, not proof that people find rooms better.

## Suggested final project evaluation

Compare (A) pure random generation, (B) reject-unreachable random generation, and (C) search optimization on identical seeded runs. Measure reachable-room fraction, enemy spacing, variety, spawn safety, treasure-before-miniboss routing, search cost, and eventual simulated player survival. Test with at least 30-100 seeds and report mean and variability.

## Next steps

1. Change the graph to generate arbitrary connected topology and map each room edge to a door.
2. Introduce a deterministic combat simulator with two skill profiles; record damage received, win rate, and time to complete.
3. Redefine fairness using successful encounters and avoidable damage, not just layout proxies.
4. Export Godot-compatible JSON and instantiate room scenes from tile maps.

## Repository checklist

- [ ] Push all files to your actual repository.
- [ ] Copy the actual repository URL and `git rev-parse HEAD` SHA into the PDF.
- [ ] Confirm the exact reproduction command on your own computer.
- [ ] Submit `lastname-firstname-project-definition.pdf` before November 12, 2026, 9:30 a.m. MST.
