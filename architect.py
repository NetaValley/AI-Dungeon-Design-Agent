"""AI Dungeon Architect, a standard-library simulated annealing agent."""
import argparse
import copy
import json
import math
from pathlib import Path
from time import perf_counter
import random
from collections import deque

SIZE = 9
ENTRY = (0, 4)
EXIT = (8, 4)
START, BOSS = 0, 6
BASE_EDGES = {(0, 1), (1, 2), (2, 3), (3, 6), (1, 4), (3, 5)}
OPTIONAL_EDGES = ((2, 4), (2, 5), (4, 5))
ENEMY_TYPES = ('snake', 'bird')
ACTIONS = ('wall', 'enemy_pos', 'enemy_type', 'swap_kind', 'edge')
CASES = ('supported', 'blocked', 'impossible', 'unsupported')


def neighbors(p):
    x, y = p
    for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
        if 0 <= q[0] < SIZE and 0 <= q[1] < SIZE:
            yield q


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def shortest_path(room):
    blocked = set(map(tuple, room['walls']))
    if ENTRY in blocked or EXIT in blocked:
        return []
    q = deque([ENTRY])
    prev = {ENTRY: None}
    while q:
        cur = q.popleft()
        if cur == EXIT:
            path = []
            while cur is not None:
                path.append(cur)
                cur = prev[cur]
            return list(reversed(path))
        for nxt in neighbors(cur):
            if nxt not in blocked and nxt not in prev:
                prev[nxt] = cur
                q.append(nxt)
    return []


def random_room(rng, kind):
    walls = []
    for y in range(SIZE):
        for x in range(SIZE):
            if (x, y) not in (ENTRY, EXIT) and rng.random() < 0.19:
                walls.append((x, y))
    free = [(x, y) for y in range(SIZE) for x in range(SIZE)
            if (x, y) not in walls and (x, y) not in (ENTRY, EXIT)]
    rng.shuffle(free)
    count = {'start': 0, 'treasure': 0, 'enemy': 4, 'miniboss': 2}[kind]
    enemies = [{'pos': p, 'type': ENEMY_TYPES[i % 2]} for i, p in enumerate(free[:count])]
    return {'walls': walls, 'enemies': enemies}


def random_dungeon(rng):
    kinds = {0: 'start', 6: 'miniboss'}
    treasure = rng.choice((1, 2, 3, 4, 5))
    for i in range(1, 6):
        kinds[i] = 'treasure' if i == treasure else 'enemy'
    edges = set(BASE_EDGES)
    for edge in OPTIONAL_EDGES:
        if rng.random() < 0.35:
            edges.add(edge)
    return {'kinds': kinds, 'edges': edges,
            'rooms': {i: random_room(rng, kinds[i]) for i in range(7)}}


def graph_distance(edges, start):
    adj = {i: set() for i in range(7)}
    for a, b in edges:
        adj[a].add(b)
        adj[b].add(a)
    d = {start: 0}
    q = deque([start])
    while q:
        cur = q.popleft()
        for v in adj[cur]:
            if v not in d:
                d[v] = d[cur] + 1
                q.append(v)
    return d, adj


def score_room(room, kind):
    path = shortest_path(room)
    if not path:
        return 0.0, {'reachable': False, 'path_length': None}
    length = len(path) - 1
    # A straight 8-step hallway gets a low interest score. Extremely long detours also score poorly.
    route_interest = max(0.0, 1.0 - abs(length - 14) / 14)
    wall_fraction = len(room['walls']) / (SIZE * SIZE - 2)
    geometry = max(0.0, 1.0 - abs(wall_fraction - 0.19) / 0.19)
    enemies = room['enemies']
    spacing = spawn_safety = diversity = 0.0
    if kind in ('start', 'treasure'):
        # Noncombat rooms must not have enemies in this prototype.
        enemy_quality = 1.0 if not enemies else 0.0
    else:
        positions = [tuple(e['pos']) for e in enemies]
        pair_distances = [distance(a, b) for i, a in enumerate(positions)
                          for b in positions[i+1:]]
        spacing = (sum(min(d / 4, 1.0) for d in pair_distances) / len(pair_distances)
                   if pair_distances else 0.0)
        diversity = len(set(e['type'] for e in enemies)) / len(ENEMY_TYPES)
        # Spawn camping is a proxy for unfair pressure, not a combat simulation.
        spawn_safety = sum(1 for p in positions if distance(p, ENTRY) >= 3) / max(1, len(positions))
        expected = 2 if kind == 'miniboss' else 4
        count_match = max(0, 1 - abs(len(enemies) - expected) / expected)
        enemy_quality = 0.3 * spacing + 0.25 * diversity + 0.3 * spawn_safety + 0.15 * count_match
    result = 0.3 * route_interest + 0.2 * geometry + 0.5 * enemy_quality
    return result, {'reachable': True, 'path_length': length,
                    'route_interest': round(route_interest, 3),
                    'geometry': round(geometry, 3),
                    'enemy_quality': round(enemy_quality, 3),
                    'enemy_spacing': round(spacing, 3) if enemies else None,
                    'spawn_safety': round(spawn_safety, 3) if enemies else None,
                    'enemy_type_diversity': round(diversity, 3) if enemies else None,
                    'enemy_count': len(enemies)}


def score_dungeon(dungeon):
    kinds = dungeon['kinds']
    scores = {i: score_room(dungeon['rooms'][i], kinds[i]) for i in range(7)}
    d0, adj = graph_distance(dungeon['edges'], START)
    db, _ = graph_distance(dungeon['edges'], BOSS)
    treasure = next(i for i in kinds if kinds[i] == 'treasure')
    boss_distance = d0.get(BOSS)
    treasure_distance = d0.get(treasure)
    side_branch = len(adj[treasure]) == 1
    graph_connected = len(d0) == len(kinds)
    reachable_rooms = sum(info['reachable'] for _, info in scores.values())
    playable = graph_connected and reachable_rooms == len(kinds)
    map_quality = 0.0
    detour = None
    mean_pair_distance = None
    if graph_connected:
        detour = treasure_distance + db[treasure] - boss_distance
        branch = 1.0 if side_branch else 0.35
        treasure_before_boss = float(treasure_distance < boss_distance)
        boss_depth = min(boss_distance / 4, 1)
        enemy_before_boss = sum(kinds[i] == 'enemy' and d0[i] < boss_distance for i in kinds)
        pacing = min(enemy_before_boss / 2, 1.0)
        # An optional reward should require a short excursion from the direct boss route.
        route_quality = max(0.0, 1 - abs(detour - 2) / 4)
        pair_distances = [distance for i in kinds
                          for j, distance in graph_distance(dungeon['edges'], i)[0].items() if i < j]
        mean_pair_distance = sum(pair_distances) / len(pair_distances)
        access = max(0.0, 1 - (mean_pair_distance - 1) / 5)
        map_quality = (0.25 * branch + 0.25 * treasure_before_boss + 0.2 * boss_depth
                       + 0.15 * pacing + 0.1 * route_quality + 0.05 * access)
    average_room_quality = sum(score for score, _ in scores.values()) / len(scores)
    total = (0.72 * average_room_quality + 0.28 * map_quality) if playable else 0.0
    return total, {'playable': playable, 'room_quality': round(average_room_quality, 4),
                   'map_quality': round(map_quality, 4), 'treasure_node': treasure,
                   'treasure_is_side_branch': side_branch, 'treasure_distance': treasure_distance,
                   'treasure_detour': detour, 'miniboss_distance': boss_distance,
                   'mean_pair_distance': mean_pair_distance,
                   'graph_connected': graph_connected, 'reachable_nodes': sorted(d0),
                   'navigable_rooms': reachable_rooms,
                   'rooms': {str(i): detail for i, (_, detail) in scores.items()}}


def free_tiles(room):
    occupied = set(room['walls']) | {tuple(enemy['pos']) for enemy in room['enemies']}
    return [(x, y) for y in range(SIZE) for x in range(SIZE)
            if (x, y) not in occupied and (x, y) not in (ENTRY, EXIT)]


def propose(dungeon, rng, percepts):
    out = copy.deepcopy(dungeon)
    action = rng.choice(('wall', *ACTIONS))
    if action == 'edge':
        edge = rng.choice(OPTIONAL_EDGES)
        added = edge not in out['edges']
        out['edges'].symmetric_difference_update({edge})
        return out, {'action': action, 'edge': edge, 'added': added}

    if action == 'swap_kind':
        a = percepts['treasure_node']
        b = rng.choice([i for i in range(1, 6) if i != a])
        old_enemies = out['rooms'][b]['enemies']
        out['kinds'][a], out['kinds'][b] = 'enemy', 'treasure'
        free = free_tiles(out['rooms'][a])
        rng.shuffle(free)
        enemies = [{'pos': p, 'type': ENEMY_TYPES[j % 2]} for j, p in enumerate(free[:4])]
        out['rooms'][a]['enemies'] = enemies
        out['rooms'][b]['enemies'] = []
        return out, {'action': action, 'previous_treasure': a, 'new_treasure': b,
                     'removed_enemies': old_enemies, 'added_enemies': enemies}

    if action == 'wall':
        blocked = [i for i, detail in percepts['rooms'].items() if not detail['reachable']]
        repair = bool(blocked) and rng.random() < 0.5
        i = int(rng.choice(blocked)) if repair else rng.randrange(7)
        room = out['rooms'][i]
        walls = room['walls']
        free = free_tiles(room)
        keep_treasure_capacity = out['kinds'][i] == 'treasure' and len(free) <= 4
        options = walls if (repair and walls) or keep_treasure_capacity else walls + free
        position = rng.choice(sorted(options))
        added = position not in walls
        if added:
            walls.append(position)
        else:
            walls.remove(position)
        return out, {'action': action, 'room': i, 'position': position, 'added': added,
                     'repair_biased': repair}

    i = rng.choice([i for i, room in out['rooms'].items() if room['enemies']])
    room = out['rooms'][i]
    index = rng.randrange(len(room['enemies']))
    enemy = room['enemies'][index]
    effect = {'action': action, 'room': i, 'enemy_index': index}
    if action == 'enemy_type':
        effect['from'] = enemy['type']
        enemy['type'] = 'bird' if enemy['type'] == 'snake' else 'snake'
        effect['to'] = enemy['type']
    else:
        options = free_tiles(room)
        if options:
            effect['from'] = enemy['pos']
            enemy['pos'] = rng.choice(options)
            effect['to'] = enemy['pos']
        else:
            effect['no_op'] = 'no_free_tile'
    return out, effect


def mutate(dungeon, rng):
    return propose(dungeon, rng, score_dungeon(dungeon)[1])[0]


def state_key(dungeon):
    return (tuple(sorted(dungeon['edges'])),
            tuple((dungeon['kinds'][i], tuple(sorted(room['walls'])),
                   tuple(sorted((tuple(enemy['pos']), enemy['type']) for enemy in room['enemies'])))
                  for i, room in sorted(dungeon['rooms'].items())))


def energy(score, detail):
    if detail['playable']:
        return score
    return -((7 - detail['navigable_rooms']) + (7 - len(detail['reachable_nodes']))) / 14


def acceptance(delta, temperature, rng):
    if delta >= 0:
        return 1.0, None, True
    probability = math.exp(delta / temperature)
    draw = rng.random()
    return probability, draw, draw < probability


def search(dungeon, rng, steps):
    current = best = dungeon
    current_score, current_detail = score_dungeon(current)
    initial_score, initial_detail = current_score, current_detail
    best_score, best_detail = current_score, current_detail
    current_key = state_key(current)
    cache = {current_key: (current_score, current_detail)}
    accepted = neutral = score_neutral = repeats = no_ops = 0
    trace = []
    for step in range(steps):
        candidate, effect = propose(current, rng, current_detail)
        key = state_key(candidate)
        no_op = key == current_key
        cached = key in cache
        if not cached:
            cache[key] = score_dungeon(candidate)
        candidate_score, candidate_detail = cache[key]
        delta = energy(candidate_score, candidate_detail) - energy(current_score, current_detail)
        temperature = 0.06 * (1 - step / steps) + 0.002
        probability, draw, accepted_now = ((0.0, None, False) if no_op
                                            else acceptance(delta, temperature, rng))
        no_ops += no_op
        repeats += cached and not no_op
        neutral += delta == 0 and not no_op
        tied_score = candidate_score == current_score and not no_op
        score_neutral += tied_score
        previous_score = current_score
        if accepted_now:
            current, current_score, current_detail, current_key = candidate, candidate_score, candidate_detail, key
            accepted += 1
        if energy(candidate_score, candidate_detail) > energy(best_score, best_detail):
            best, best_score, best_detail = candidate, candidate_score, candidate_detail
        trace.append({'step': step + 1, 'effect': effect, 'candidate_score': candidate_score,
                      'candidate_metrics': candidate_detail, 'previous_score': previous_score,
                      'current_score': current_score, 'best_score': best_score,
                      'temperature': temperature, 'energy_delta': delta, 'probability': probability,
                      'draw': draw, 'accepted': accepted_now, 'cached': cached, 'no_op': no_op,
                      'neutral': delta == 0 and not no_op, 'score_neutral': tied_score})
    return best, {'accepted': accepted, 'attempted_mutations': steps, 'evaluations': len(cache),
                  'neutral_mutations': neutral, 'repeat_mutations': repeats, 'no_ops': no_ops,
                  'score_neutral_mutations': score_neutral,
                  'initial_score': initial_score, 'initial': initial_detail,
                  'best_score': best_score, 'best': best_detail, 'trace': trace}


def optimize(dungeon, rng, steps):
    best, evidence = search(dungeon, rng, max(0, steps))
    return copy.deepcopy(best), evidence['accepted']


def render_room(room):
    walls = set(map(tuple, room['walls']))
    enemies = {tuple(e['pos']): 'S' if e['type'] == 'snake' else 'B' for e in room['enemies']}
    path = set(shortest_path(room))
    lines = []
    for y in range(SIZE):
        row = ''
        for x in range(SIZE):
            p = (x, y)
            row += 'I' if p == ENTRY else 'O' if p == EXIT else '#' if p in walls else enemies.get(p, '+' if p in path else '.')
        lines.append(row)
    return '\n'.join(lines)


def as_json(dungeon):
    return {'kinds': {str(i): kind for i, kind in dungeon['kinds'].items()},
            'edges': sorted([list(e) for e in dungeon['edges']]),
            'rooms': {str(i): room for i, room in dungeon['rooms'].items()}}


def run_case(case='supported', seed=42, steps=400, grid_size=SIZE):
    start_time = perf_counter()
    result = {'case': case, 'seed': seed, 'steps': steps, 'grid_size': grid_size,
              'room_count': 7, 'available_actions': ACTIONS, 'status': 'INVALID_INPUT',
              'success': False, 'initial_dungeon': None, 'dungeon': None,
              'initial_score': None, 'best_score': None, 'initial': None, 'best': None,
              'accepted': 0, 'attempted_mutations': 0, 'evaluations': 0, 'trace': [],
              'neutral_mutations': 0, 'score_neutral_mutations': 0,
              'repeat_mutations': 0, 'no_ops': 0}
    if type(seed) is not int:
        result['reason'] = 'seed_must_be_an_integer'
    elif type(steps) is not int or not 1 <= steps <= 10000:
        result['reason'] = 'steps_must_be_1_to_10000'
    elif type(grid_size) is not int or grid_size != SIZE:
        result['reason'] = 'only_9_by_9_grids_are_supported'
    elif case not in CASES:
        result['reason'] = 'unknown_case'
    elif case == 'unsupported':
        result['reason'] = 'unsupported_requested_environment'
    else:
        rng = random.Random(seed)
        initial = random_dungeon(rng)
        if case == 'blocked':
            # Keep the generated dungeon and seal the start with a vertical wall.
            initial['rooms'][START]['walls'] = sorted(
                set(initial['rooms'][START]['walls']) | {(4, y) for y in range(SIZE)})
        elif case == 'impossible':
            # No optional edge touches the start node.
            initial['edges'].remove((0, 1))
        best, evidence = search(initial, rng, steps)
        result.update(evidence, initial_dungeon=as_json(initial), dungeon=as_json(best))
        result['success'] = evidence['best']['playable']
        result['status'] = 'SUCCESS' if result['success'] else 'UNPLAYABLE'
        result['reason'] = ('budget_exhausted_with_playable_design' if result['success']
                            else 'budget_exhausted_without_playable_design')
    result['elapsed_seconds'] = perf_counter() - start_time
    return result


def trace_text(result):
    lines = [f"{result['status']} | {result['reason']} | seed={result['seed']} | case={result['case']}",
             f"Initial score={result['initial_score']} | best score={result['best_score']}"]
    for step in result['trace']:
        metrics = step['candidate_metrics']
        decision = 'accepted' if step['accepted'] else 'rejected'
        lines.append(f"{step['step']:4} {step['effect']} | {decision} | "
                     f"candidate={step['candidate_score']:.4f} current={step['current_score']:.4f} "
                     f"best={step['best_score']:.4f} | BFS {metrics['navigable_rooms']}/7 rooms "
                     f"graph={len(metrics['reachable_nodes'])}/7 | cached={step['cached']} "
                     f"neutral={step['neutral']}")
    return '\n'.join(lines) + '\n'


def cli_integer(value):
    try:
        return int(value)
    except ValueError:
        return value


def main(default_output='result.json'):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=cli_integer, default=42)
    parser.add_argument('--steps', type=cli_integer, default=400)
    parser.add_argument('--case', default='supported', help=', '.join(CASES))
    parser.add_argument('--grid-size', type=cli_integer, default=SIZE)
    parser.add_argument('--output', type=Path, default=Path(default_output))
    parser.add_argument('--trace', type=Path)
    args = parser.parse_args()
    result = run_case(args.case, args.seed, args.steps, args.grid_size)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    if args.trace:
        args.trace.parent.mkdir(parents=True, exist_ok=True)
        args.trace.write_text(trace_text(result), encoding='utf-8')
    print(trace_text({**result, 'trace': []}), end='')
    if result['dungeon']:
        dungeon = result['dungeon']
        print('Dungeon node types:', ', '.join(f'{i}:{kind}' for i, kind in dungeon['kinds'].items()))
        print('Room connections:', dungeon['edges'])
        print('Legend: I=entrance O=exit #=wall +=shortest path S=snake B=bird')
        for i in ('1', '6'):
            print(f"ROOM {i} ({dungeon['kinds'][i]})")
            print(render_room(dungeon['rooms'][i]))
    print(f'Result saved: {args.output}')
    return {'SUCCESS': 0, 'UNPLAYABLE': 1, 'INVALID_INPUT': 2}[result['status']]


if __name__ == '__main__':
    raise SystemExit(main())
