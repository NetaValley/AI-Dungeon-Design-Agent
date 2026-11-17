## supported-seed42

```text
SUCCESS | budget_exhausted_with_playable_design | seed=42 | case=supported
Initial score=0.8439114250363704 | best score=0.908505942976791
  10 {'action': 'enemy_type', 'room': 6, 'enemy_index': 1, 'from': 'bird', 'to': 'snake'} | rejected | candidate=0.8381 current=0.8446 best=0.8535 | BFS 7/7 rooms graph=7/7 | cached=False neutral=False
   3 {'action': 'edge', 'edge': (2, 4), 'added': True} | accepted | candidate=0.8509 current=0.8509 best=0.8509 | BFS 7/7 rooms graph=7/7 | cached=True neutral=False
```

## supported-seed7

```text
SUCCESS | budget_exhausted_with_playable_design | seed=7 | case=supported
Initial score=0.8603083227961406 | best score=0.8946149179458593
  51 {'action': 'edge', 'edge': (2, 4), 'added': True} | rejected | candidate=0.8413 current=0.8932 best=0.8946 | BFS 7/7 rooms graph=7/7 | cached=False neutral=False
  60 {'action': 'edge', 'edge': (2, 5), 'added': False} | accepted | candidate=0.8852 current=0.8852 best=0.8946 | BFS 7/7 rooms graph=7/7 | cached=True neutral=False
```

## blocked-seed42

```text
SUCCESS | budget_exhausted_with_playable_design | seed=42 | case=blocked
Initial score=0.0 | best score=0.9072898557424303
  18 {'action': 'wall', 'room': 0, 'position': (4, 7), 'added': False, 'repair_biased': True} | accepted | candidate=0.8479 current=0.8479 best=0.8479 | BFS 7/7 rooms graph=7/7 | cached=False neutral=False
  35 {'action': 'swap_kind', 'previous_treasure': 4, 'new_treasure': 3, 'removed_enemies': [{'pos': (5, 1), 'type': 'snake'}, {'pos': (3, 5), 'type': 'bird'}, {'pos': (1, 2), 'type': 'snake'}, {'pos': (5, 0), 'type': 'bird'}], 'added_enemies': [{'pos': (5, 8), 'type': 'snake'}, {'pos': (0, 0), 'type': 'bird'}, {'pos': (3, 0), 'type': 'snake'}, {'pos': (5, 0), 'type': 'bird'}]} | rejected | candidate=0.8470 current=0.9065 best=0.9073 | BFS 7/7 rooms graph=7/7 | cached=False neutral=False
 135 {'action': 'edge', 'edge': (2, 4), 'added': True} | accepted | candidate=0.8317 current=0.8317 best=0.9073 | BFS 7/7 rooms graph=7/7 | cached=True neutral=False
```

## impossible-case

```text
UNPLAYABLE | budget_exhausted_without_playable_design | seed=42 | case=impossible
Initial score=0.0 | best score=0.0
   1 {'action': 'swap_kind', 'previous_treasure': 1, 'new_treasure': 5, 'removed_enemies': [{'pos': (3, 6), 'type': 'snake'}, {'pos': (7, 2), 'type': 'bird'}, {'pos': (5, 5), 'type': 'snake'}, {'pos': (4, 1), 'type': 'bird'}], 'added_enemies': [{'pos': (8, 0), 'type': 'snake'}, {'pos': (1, 6), 'type': 'bird'}, {'pos': (2, 8), 'type': 'snake'}, {'pos': (3, 0), 'type': 'bird'}]} | accepted | candidate=0.0000 current=0.0000 best=0.0000 | BFS 7/7 rooms graph=1/7 | cached=False neutral=True
 372 {'action': 'wall', 'room': 2, 'position': (8, 5), 'added': True, 'repair_biased': False} | rejected | candidate=0.0000 current=0.0000 best=0.0000 | BFS 6/7 rooms graph=1/7 | cached=False neutral=False
 106 {'action': 'enemy_type', 'room': 6, 'enemy_index': 1, 'from': 'snake', 'to': 'bird'} | accepted | candidate=0.0000 current=0.0000 best=0.0000 | BFS 7/7 rooms graph=1/7 | cached=True neutral=True
```

## unsupported-case

```text
INVALID_INPUT | unsupported_requested_environment | seed=42 | case=unsupported
Initial score=None | best score=None
```
