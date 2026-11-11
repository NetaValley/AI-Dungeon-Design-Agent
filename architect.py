"""AI Dungeon Architect proof of concept. Python 3.10+, standard library only.

The score is an explicitly defined DESIGN HEURISTIC, not a human fairness metric.
Run: python architect.py --seed 42 --steps 400
"""
import argparse
import copy
import json
import random
from collections import deque

SIZE = 9
ENTRY = (0, 4)
EXIT = (8, 4)
START, BOSS = 0, 6
BASE_EDGES = {(0, 1), (1, 2), (2, 3), (3, 6), (1, 4), (3, 5)}
OPTIONAL_EDGES = {(2, 4), (2, 5), (4, 5)}
ENEMY_TYPES = ('snake', 'bird')


def neighbors(p):
    x, y = p
    for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
        if 0 <= q[0] < SIZE and 0 <= q[1] < SIZE:
            yield q


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def shortest_path(room):
    blocked = set(map(tuple, room['walls']))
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
                    'enemy_quality': round(enemy_quality, 3)}


def score_dungeon(dungeon):
    kinds = dungeon['kinds']
    scores = {i: score_room(dungeon['rooms'][i], kinds[i]) for i in range(7)}
    playable = all(info['reachable'] for _, info in scores.values())
    d0, adj = graph_distance(dungeon['edges'], START)
    db, _ = graph_distance(dungeon['edges'], BOSS)
    treasure = next(i for i in kinds if kinds[i] == 'treasure')
    # Goal: one side branch, accessed before the miniboss, with some risk between.
    branch = 1.0 if len(adj[treasure]) == 1 and treasure not in (START, BOSS) else 0.35
    treasure_before_boss = 1.0 if d0[treasure] < d0[BOSS] else 0.0
    boss_depth = min(d0[BOSS] / 4, 1)
    enemy_before_boss = sum(kinds[i] == 'enemy' and d0[i] < d0[BOSS] for i in kinds)
    pacing = min(enemy_before_boss / 2, 1.0)
    map_quality = 0.3 * branch + 0.3 * treasure_before_boss + 0.2 * boss_depth + 0.2 * pacing
    average_room_quality = sum(s for s, _ in scores.values()) / len(scores)
    total = (0.72 * average_room_quality + 0.28 * map_quality) if playable else 0.0
    return total, {'playable': playable, 'room_quality': round(average_room_quality, 4),
                   'map_quality': round(map_quality, 4), 'treasure_node': treasure,
                   'treasure_is_side_branch': len(adj[treasure]) == 1,
                   'miniboss_distance': d0[BOSS],
                   'rooms': {str(i): detail for i, (_, detail) in scores.items()}}


def mutate(dungeon, rng):
    out = copy.deepcopy(dungeon)
    operation = rng.choice(('wall', 'wall', 'enemy_pos', 'enemy_type', 'swap_kind', 'edge'))
    if operation == 'swap_kind':
        a = next(i for i in out['kinds'] if out['kinds'][i] == 'treasure')
        b = rng.choice([i for i in range(1, 6) if i != a])
        out['kinds'][a], out['kinds'][b] = out['kinds'][b], out['kinds'][a]
        # Regenerate enemies to enforce the semantics of the changed room types.
        for i in (a, b):
            walls = out['rooms'][i]['walls']
            free = [(x, y) for y in range(SIZE) for x in range(SIZE)
                    if (x, y) not in walls and (x, y) not in (ENTRY, EXIT)]
            rng.shuffle(free)
            out['rooms'][i]['enemies'] = ([{'pos': p, 'type': ENEMY_TYPES[j % 2]}
                                         for j, p in enumerate(free[:4])]
                                        if out['kinds'][i] == 'enemy' else [])
    elif operation == 'edge':
        e = rng.choice(sorted(OPTIONAL_EDGES))
        if e in out['edges']:
            out['edges'].remove(e)
        else:
            out['edges'].add(e)
    else:
        i = rng.choice(list(range(1, 7)))
        room = out['rooms'][i]
        if operation == 'wall':
            p = (rng.randrange(SIZE), rng.randrange(SIZE))
            used = [tuple(e['pos']) for e in room['enemies']]
            if p not in (ENTRY, EXIT) and p not in used:
                if p in room['walls']:
                    room['walls'].remove(p)
                else:
                    room['walls'].append(p)
        elif room['enemies']:
            e = rng.choice(room['enemies'])
            if operation == 'enemy_type':
                e['type'] = 'bird' if e['type'] == 'snake' else 'snake'
            else:
                free = [(x, y) for y in range(SIZE) for x in range(SIZE)
                        if (x, y) not in room['walls'] and (x, y) not in (ENTRY, EXIT)
                        and (x, y) not in [tuple(v['pos']) for v in room['enemies']]]
                if free:
                    e['pos'] = rng.choice(free)
    return out


def optimize(dungeon, rng, steps):
    current = copy.deepcopy(dungeon)
    current_score, _ = score_dungeon(current)
    best, best_score = copy.deepcopy(current), current_score
    accepted = 0
    for step in range(steps):
        candidate = mutate(current, rng)
        candidate_score, _ = score_dungeon(candidate)
        # Simulated annealing allows some downhill moves; helps escape local maxima.
        temperature = 0.06 * (1 - step / max(1, steps)) + 0.002
        import math
        if candidate_score >= current_score or rng.random() < math.exp((candidate_score - current_score) / temperature):
            current, current_score = candidate, candidate_score
            accepted += 1
        if current_score > best_score:
            best, best_score = copy.deepcopy(current), current_score
    return best, accepted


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=42)
    ap.add_argument('--steps', type=int, default=400)
    ap.add_argument('--output', default='result.json')
    args = ap.parse_args()
    rng = random.Random(args.seed)
    initial = random_dungeon(rng)
    initial_score, initial_detail = score_dungeon(initial)
    best, accepted = optimize(initial, rng, args.steps)
    best_score, best_detail = score_dungeon(best)
    print('AI DUNGEON ARCHITECT — PROOF OF CONCEPT')
    print(f'Seed: {args.seed} | Search iterations: {args.steps} | Accepted mutations: {accepted}')
    print(f'Initial score: {initial_score:.4f} | Final best score: {best_score:.4f}')
    print(f'Initial playable: {initial_detail["playable"]} | Final playable: {best_detail["playable"]}')
    print(f'Initial map quality: {initial_detail["map_quality"]} | Final: {best_detail["map_quality"]}')
    print('Dungeon node types:', ', '.join(f'{i}:{best["kinds"][i]}' for i in range(7)))
    print('Room connections:', sorted(best['edges']))
    print('Legend: I=entrance O=exit #=wall +=shortest path S=snake B=bird')
    for i in (1, 6):
        print(f'\nROOM {i} ({best["kinds"][i]})\n{render_room(best["rooms"][i])}')
    with open(args.output, 'w', encoding='utf8') as f:
        json.dump({'seed': args.seed, 'steps': args.steps, 'accepted': accepted,
                   'initial_score': initial_score, 'initial': initial_detail,
                   'best_score': best_score, 'best': best_detail,
                   'dungeon': as_json(best)}, f, indent=2)
    print(f'\nResult saved: {args.output}')


if __name__ == '__main__':
    main()
