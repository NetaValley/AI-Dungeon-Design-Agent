"""AI Dungeon Architect, a standard-library simulated annealing agent."""
import argparse
import copy
import json
import math
from pathlib import Path
from time import perf_counter
import random
from collections import deque

SIZE = 9  # Legacy-room fallback for callers that provide only walls.
DEFAULT_GRID_SIZE = 28
MIN_GRID_SIZE = 16
MAX_GRID_SIZE = 64
ROOM_SHAPES = ('rectangle', 'L', 'T', 'cross', 'chambers', 'cavern')
ENTRY = (0, 4)
EXIT = (8, 4)
START, BOSS = 0, 6
BASE_EDGES = {(0, 1), (1, 2), (2, 3), (3, 6), (1, 4), (3, 5)}
OPTIONAL_EDGES = ((2, 4), (2, 5), (4, 5))
ENEMY_TYPES = ('snake', 'bird')
ACTIONS = ('wall', 'enemy_pos', 'enemy_type', 'swap_kind', 'edge', 'shape')
CASES = ('supported', 'blocked', 'impossible', 'unsupported', 'disconnected')


def dimensions(room):
    return room.get('width', SIZE), room.get('height', SIZE)


def entrances(room):
    width, height = dimensions(room)
    return ((0, height // 2), (width - 1, height // 2)) if 'floor' in room else (ENTRY, EXIT)


def walkable_floor(room):
    if 'floor' in room:
        return set(map(tuple, room['floor']))
    width, height = dimensions(room)
    return {(x, y) for y in range(height) for x in range(width)}


def neighbors(p, width=SIZE, height=SIZE):
    x, y = p
    for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
        if 0 <= q[0] < width and 0 <= q[1] < height:
            yield q


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def shortest_path(room):
    floor = walkable_floor(room)
    blocked = set(map(tuple, room['walls']))
    entry, exit_ = entrances(room)
    if entry not in floor or exit_ not in floor or entry in blocked or exit_ in blocked:
        return []
    width, height = dimensions(room)
    q = deque([entry])
    prev = {entry: None}
    while q:
        cur = q.popleft()
        if cur == exit_:
            path = []
            while cur is not None:
                path.append(cur)
                cur = prev[cur]
            return list(reversed(path))
        for nxt in neighbors(cur, width, height):
            if nxt in floor and nxt not in blocked and nxt not in prev:
                prev[nxt] = cur
                q.append(nxt)
    return []


def carve_rectangle(floor, x0, y0, x1, y1):
    floor.update((x, y) for y in range(max(1, y0), y1)
                 for x in range(max(1, x0), x1))


def generate_floor(rng, width, height, shape):
    """Construct one irregular connected room, including both lateral doorways."""
    cx, cy = width // 2, height // 2
    floor = set()
    if shape == 'rectangle':
        carve_rectangle(floor, 1, 1, width - 1, height - 1)
    elif shape == 'L':
        carve_rectangle(floor, 1, 1, rng.randint(cx, width - 4), height - 1)
        carve_rectangle(floor, 1, rng.randint(2, cy), width - 1, height - 1)
    elif shape == 'T':
        carve_rectangle(floor, 1, 1, width - 1, rng.randint(4, cy + 1))
        carve_rectangle(floor, cx - 3, 1, cx + 4, height - 1)
    elif shape == 'cross':
        carve_rectangle(floor, 1, cy - 3, width - 1, cy + 4)
        carve_rectangle(floor, cx - 3, 1, cx + 4, height - 1)
    elif shape == 'chambers':
        # Two large chambers, connected by a horizontal corridor.
        split = cx
        carve_rectangle(floor, 1, rng.randint(2, 4), split - 2, height - rng.randint(2, 4))
        carve_rectangle(floor, split + 2, rng.randint(2, 4), width - 1, height - rng.randint(2, 4))
        carve_rectangle(floor, split - 3, cy - 2, split + 4, cy + 3)
    elif shape == 'cavern':
        # Radially perturbed ellipse, followed by smoothing through local variation.
        radius = [rng.uniform(0.75, 1.12) for _ in range(16)]
        for y in range(1, height - 1):
            for x in range(1, width - 1):
                angle = math.atan2((y - cy) / (height / 2), (x - cx) / (width / 2))
                t = (angle + math.pi) * len(radius) / (2 * math.pi)
                low = int(t) % len(radius)
                blend = t - int(t)
                r = radius[low] * (1 - blend) + radius[(low + 1) % len(radius)] * blend
                ell = math.hypot((x - cx) / max(1, width * 0.47), (y - cy) / max(1, height * 0.47))
                if ell < r:
                    floor.add((x, y))
    else:
        raise ValueError(f'unknown room shape: {shape}')

    # Door approach lanes: guarantee each door joins the main corridor.
    floor.update((x, cy) for x in range(width))
    for x in range(0, min(5, width)):
        floor.update((x, y) for y in range(max(1, cy - 1), min(height - 1, cy + 2)))
    for x in range(max(0, width - 5), width):
        floor.update((x, y) for y in range(max(1, cy - 1), min(height - 1, cy + 2)))
    # Door cells lie on the outer bounding boundary; interior floor is irregular.
    return sorted(floor)


def boundary_walls(room):
    """Return wall coordinates directly outside the exposed walkable footprint.

    Boundary walls are structural geometry, distinct from the interior obstacle
    coordinates in room['walls']. Door cells remain traversable and unblocked.
    Coordinates can be -1 or equal to width/height along the outside border.
    """
    floor = walkable_floor(room)
    entry, exit_ = entrances(room)
    doors = {entry, exit_}
    boundary = set()
    for x, y in floor:
        for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
            neighbor = (x + dx, y + dy)
            if neighbor not in floor and neighbor not in doors:
                boundary.add(neighbor)
    return boundary


def room_free_positions(room):
    blocked = set(map(tuple, room['walls']))
    return sorted(walkable_floor(room) - blocked - set(entrances(room)))


def populate_enemies(rng, room, kind):
    choices = room_free_positions(room)
    entry, exit_ = entrances(room)
    choices = [p for p in choices if distance(p, entry) >= 3 and distance(p, exit_) >= 2]
    rng.shuffle(choices)
    count = {'start': 0, 'treasure': 0, 'enemy': 4, 'miniboss': 2}[kind]
    room['enemies'] = [{'pos': p, 'type': ENEMY_TYPES[i % 2]} for i, p in enumerate(choices[:count])]


def random_room(rng, kind, grid_size=DEFAULT_GRID_SIZE, shape=None):
    # Width and height are independent; the input grid size is a maximum, not a forced size.
    low = max(16, grid_size // 2 + 2)
    width, height = rng.randint(low, grid_size), rng.randint(low, grid_size)
    shape = shape or rng.choice(ROOM_SHAPES)
    room = {'shape': shape, 'width': width, 'height': height,
            'floor': generate_floor(rng, width, height, shape),
            'walls': [], 'enemies': []}
    floor = walkable_floor(room)
    protected = set()
    cy = height // 2
    for x in range(width):
        protected.update((x, y) for y in range(max(0, cy - 1), min(height, cy + 2)))
    candidates = sorted(floor - protected)
    rng.shuffle(candidates)
    count = int(len(floor) * rng.uniform(0.045, 0.12))
    room['walls'] = sorted(candidates[:count])
    populate_enemies(rng, room, kind)
    return room


def random_dungeon(rng, grid_size=DEFAULT_GRID_SIZE):
    kinds = {0: 'start', 6: 'miniboss'}
    treasure = rng.choice((1, 2, 3, 4, 5))
    for i in range(1, 6):
        kinds[i] = 'treasure' if i == treasure else 'enemy'
    edges = set(BASE_EDGES)
    for edge in OPTIONAL_EDGES:
        if rng.random() < 0.35:
            edges.add(edge)
    return {'kinds': kinds, 'edges': edges, 'grid_size': grid_size,
            'rooms': {i: random_room(rng, kinds[i], grid_size) for i in range(7)}}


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


def graph_feasibility(dungeon):
    """Necessary reachability condition under all permitted edge mutations."""
    possible_edges = dungeon['edges'] | set(OPTIONAL_EDGES)
    reachable, _ = graph_distance(possible_edges, START)
    missing = sorted(set(dungeon['kinds']) - set(reachable))
    return {'possible': not missing, 'reachable_nodes': sorted(reachable),
            'unreachable_nodes': missing, 'possible_edges': sorted(possible_edges)}


def score_room(room, kind):
    path = shortest_path(room)
    floor = walkable_floor(room)
    width, height = dimensions(room)
    obstacles = set(map(tuple, room['walls']))
    entry, exit_ = entrances(room)
    if not path:
        return 0.0, {'reachable': False, 'path_length': None}
    length = len(path) - 1
    # Preserve old scoring categories, scaling desired route length by room width.
    target_length = max(14, int(width * 1.5))
    route_interest = max(0.0, 1.0 - abs(length - target_length) / target_length)
    wall_fraction = len(obstacles) / max(1, len(floor) - 2)
    geometry = max(0.0, 1.0 - abs(wall_fraction - 0.10) / 0.15)
    # Distinguish room footprint complexity from interior obstacle density.
    footprint_ratio = len(floor) / (width * height)
    shape_variety = min(1.0, max(0.0, (1.0 - footprint_ratio) / 0.55))
    enemies = room['enemies']
    spacing = spawn_safety = diversity = 0.0
    if kind in ('start', 'treasure'):
        enemy_quality = 1.0 if not enemies else 0.0
    else:
        positions = [tuple(e['pos']) for e in enemies]
        pair_distances = [distance(a, b) for i, a in enumerate(positions)
                          for b in positions[i+1:]]
        spacing = (sum(min(d / 5, 1.0) for d in pair_distances) / len(pair_distances)
                   if pair_distances else 0.0)
        diversity = len(set(e['type'] for e in enemies)) / len(ENEMY_TYPES)
        spawn_safety = sum(1 for p in positions if distance(p, entry) >= 3) / max(1, len(positions))
        expected = 2 if kind == 'miniboss' else 4
        count_match = max(0, 1 - abs(len(enemies) - expected) / expected)
        enemy_quality = 0.3 * spacing + 0.25 * diversity + 0.3 * spawn_safety + 0.15 * count_match
    # Existing room measures preserved, plus a footprint shape score.
    result = 0.27 * route_interest + 0.18 * geometry + 0.45 * enemy_quality + 0.10 * shape_variety
    return result, {'reachable': True, 'path_length': length,
                    'route_interest': round(route_interest, 3),
                    'geometry': round(geometry, 3),
                    'shape_variety': round(shape_variety, 3),
                    'shape': room.get('shape', 'rectangle'),
                    'width': width, 'height': height,
                    'floor_tiles': len(floor), 'obstacle_tiles': len(obstacles),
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
    occupied = set(map(tuple, room['walls'])) | {tuple(enemy['pos']) for enemy in room['enemies']}
    return sorted(walkable_floor(room) - occupied - set(entrances(room)))


def propose(dungeon, rng, percepts):
    out = copy.deepcopy(dungeon)
    action = rng.choice(ACTIONS)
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
        populate_enemies(rng, out['rooms'][a], 'enemy')
        enemies = out['rooms'][a]['enemies']
        out['rooms'][b]['enemies'] = []
        return out, {'action': action, 'previous_treasure': a, 'new_treasure': b,
                     'removed_enemies': old_enemies, 'added_enemies': enemies}

    if action == 'shape':
        i = rng.randrange(7)
        room = out['rooms'][i]
        old = room.get('shape', 'rectangle')
        shape = rng.choice([shape for shape in ROOM_SHAPES if shape != old])
        width, height = dimensions(room)
        # Occasionally vary dimensions as well as shape, within the original canvas.
        max_grid = out.get('grid_size', DEFAULT_GRID_SIZE)
        low = max(MIN_GRID_SIZE, max_grid // 2 + 2)
        if rng.random() < 0.35 or min(width, height) < MIN_GRID_SIZE:
            width, height = rng.randint(low, max_grid), rng.randint(low, max_grid)
        room['width'], room['height'], room['shape'] = width, height, shape
        room['floor'] = generate_floor(rng, width, height, shape)
        allowed = walkable_floor(room) - set(entrances(room))
        room['walls'] = sorted(set(map(tuple, room['walls'])) & allowed)
        populate_enemies(rng, room, out['kinds'][i])
        return out, {'action': 'shape', 'room': i, 'from': old, 'to': shape,
                     'width': width, 'height': height}

    if action == 'wall':
        blocked = [i for i, detail in percepts['rooms'].items() if not detail['reachable']]
        repair = bool(blocked) and rng.random() < 0.7
        i = int(rng.choice(blocked)) if repair else rng.randrange(7)
        room = out['rooms'][i]
        walls = room['walls']
        free = free_tiles(room)
        # Do not block outer entrances or replace enemy positions with obstacles.
        options = walls if (repair and walls) else walls + free
        if not options:
            return out, {'action': action, 'room': i, 'no_op': 'no_valid_tile'}
        position = rng.choice(sorted(options))
        added = position not in walls
        if added:
            walls.append(position)
        else:
            walls.remove(position)
        return out, {'action': action, 'room': i, 'position': position, 'added': added,
                     'repair_biased': repair}

    occupied_rooms = [i for i, room in out['rooms'].items() if room['enemies']]
    if not occupied_rooms:
        return out, {'action': action, 'no_op': 'no_enemies'}
    i = rng.choice(occupied_rooms)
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
            tuple((dungeon['kinds'][i], room.get('shape'), dimensions(room),
                   tuple(sorted(map(tuple, room.get('floor', [])))),
                   tuple(sorted(map(tuple, room['walls']))),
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
    """ASCII preview with structural perimeter walls and interior obstacles.

    I/O are doors, # is any wall, + is the BFS route, and whitespace is void.
    Includes a one-cell margin to show exterior walls around the entire shape.
    """
    width, height = dimensions(room)
    floor = walkable_floor(room)
    obstacles = set(map(tuple, room['walls']))
    perimeter = boundary_walls(room)
    enemies = {tuple(e['pos']): 'S' if e['type'] == 'snake' else 'B' for e in room['enemies']}
    path = set(shortest_path(room))
    entry, exit_ = entrances(room)
    lines = []
    for y in range(-1, height + 1):
        row = ''
        for x in range(-1, width + 1):
            p = (x, y)
            if p == entry:
                char = 'I'
            elif p == exit_:
                char = 'O'
            elif p in obstacles or p in perimeter:
                char = '#'
            elif p not in floor:
                char = ' '
            else:
                char = enemies.get(p, '+' if p in path else '.')
            row += char
        lines.append(row)
    return '\n'.join(lines)


def as_json(dungeon):
    return {'kinds': {str(i): kind for i, kind in dungeon['kinds'].items()},
            'edges': sorted([list(e) for e in dungeon['edges']]),
            'rooms': {str(i): {**room, 'entry': list(entrances(room)[0]),
                                'exit': list(entrances(room)[1]),
                                'boundary_walls': [list(p) for p in sorted(boundary_walls(room))]}
                      for i, room in dungeon['rooms'].items()}}


def run_case(case='supported', seed=42, steps=400, grid_size=DEFAULT_GRID_SIZE):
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
    elif type(grid_size) is not int or not MIN_GRID_SIZE <= grid_size <= MAX_GRID_SIZE:
        result['reason'] = 'grid_size_must_be_16_to_64'
    elif case not in CASES:
        result['reason'] = 'unknown_case'
    elif case == 'unsupported':
        result['reason'] = 'unsupported_requested_environment'
    else:
        rng = random.Random(seed)
        initial = random_dungeon(rng, grid_size)
        if case == 'blocked':
            room = initial['rooms'][START]
            width, height = dimensions(room)
            barrier_x = width // 2
            room['walls'] = sorted(set(map(tuple, room['walls'])) |
                                   (walkable_floor(room) & {(barrier_x, y) for y in range(height)}))
            # Wall barriers cannot overlap enemies.
            room['enemies'] = [e for e in room['enemies'] if tuple(e['pos']) not in room['walls']]
        elif case == 'impossible':
            initial['edges'].remove((0, 1))
        elif case == 'disconnected':
            # Room 4 can be reconnected through either allowed optional edge.
            initial['edges'] = BASE_EDGES - {(1, 4)}
        feasibility = graph_feasibility(initial)
        result['graph_feasibility'] = feasibility
        best, evidence = search(initial, rng, steps if feasibility['possible'] else 0)
        result.update(evidence, initial_dungeon=as_json(initial), dungeon=as_json(best))
        result['success'] = evidence['best']['playable']
        result['status'] = 'SUCCESS' if result['success'] else 'UNPLAYABLE'
        result['reason'] = ('structurally_unreachable_under_allowed_edges' if not feasibility['possible']
                            else 'budget_exhausted_with_playable_design' if result['success']
                            else 'budget_exhausted_without_playable_design')
    result['elapsed_seconds'] = perf_counter() - start_time
    return result


def trace_text(result):
    lines = [f"{result['status']} | {result['reason']} | seed={result['seed']} | case={result['case']}",
             f"Initial score={result['initial_score']} | best score={result['best_score']}"]
    if 'graph_feasibility' in result:
        lines.append(f"Graph feasibility: {result['graph_feasibility']}")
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
    parser.add_argument('--grid-size', type=cli_integer, default=DEFAULT_GRID_SIZE)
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
        print('Legend: I=entrance O=exit #=wall/obstacle +=shortest path S=snake B=bird; blank=outside room')
        for i in ('1', '6'):
            print(f"ROOM {i} ({dungeon['kinds'][i]})")
            print(render_room(dungeon['rooms'][i]))
    print(f'Result saved: {args.output}')
    return {'SUCCESS': 0, 'UNPLAYABLE': 1, 'INVALID_INPUT': 2}[result['status']]


if __name__ == '__main__':
    raise SystemExit(main())
