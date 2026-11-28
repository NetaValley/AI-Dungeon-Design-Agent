import json
import math
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from architect import (ACTIONS, BASE_EDGES, ENTRY, EXIT, SIZE, acceptance, as_json,
                       propose, random_dungeon, run_case, score_dungeon, shortest_path, entrances, walkable_floor, graph_feasibility)


class VerticalSliceTests(unittest.TestCase):
    def test_bfs_open_room(self):
        self.assertEqual(shortest_path({'walls': []}), [(x, ENTRY[1]) for x in range(SIZE)])

    def test_bfs_blocked_room(self):
        for walls in ([(4, y) for y in range(SIZE)], [ENTRY], [EXIT]):
            with self.subTest(walls=walls):
                self.assertEqual(shortest_path({'walls': walls}), [])

    def test_seed_is_deterministic(self):
        first = run_case(seed=42, steps=30)
        second = run_case(seed=42, steps=30)
        for result in (first, second):
            result.pop('elapsed_seconds')
        self.assertEqual(first, second)
        self.assertEqual(random_dungeon(random.Random(7)), random_dungeon(random.Random(7)))

    def test_success_case(self):
        out = run_case(seed=42, steps=400)
        self.assertEqual(out['status'], 'SUCCESS')
        self.assertEqual(len(out['trace']), 400)
        self.assertTrue(out['best']['playable'])
        self.assertGreater(out['best_score'], out['initial_score'])
        self.assertEqual(out['best_score'], max(out['initial_score'],
                         *(step['candidate_score'] for step in out['trace'])))
        self.assertTrue(any(not step['accepted'] for step in out['trace']))

    def test_blocked_case_is_recoverable(self):
        out = run_case(case='blocked', seed=42, steps=400)
        self.assertFalse(out['initial']['rooms']['0']['reachable'])
        self.assertEqual(out['status'], 'SUCCESS')
        first = next(step for step in out['trace'] if step['candidate_metrics']['playable'])
        self.assertIn(first['effect']['action'], ('wall', 'shape'))
        self.assertEqual(first['effect']['room'], 0)
        if first['effect']['action'] == 'wall':
            self.assertFalse(first['effect']['added'])
        self.assertTrue(first['accepted'])

    def test_unplayable_case(self):
        out = run_case(case='impossible', steps=30)
        self.assertEqual(out['status'], 'UNPLAYABLE')
        self.assertFalse(out['success'])
        self.assertFalse(out['best']['graph_connected'])
        self.assertEqual(out['best']['reachable_nodes'], [0])
        self.assertEqual(out['best_score'], 0)
        self.assertEqual(out['attempted_mutations'], 0)
        self.assertEqual(out['evaluations'], 1)
        self.assertEqual(out['graph_feasibility']['unreachable_nodes'], list(range(1, 7)))

    def test_addable_edge_prevents_false_rejection(self):
        dungeon = random_dungeon(random.Random(42))
        dungeon['edges'] = set(BASE_EDGES) - {(1, 4)}
        self.assertTrue(graph_feasibility(dungeon)['possible'])

    def test_disconnected_fixture_repairs_through_an_optional_edge(self):
        out = run_case(case='disconnected', seed=42, steps=80)
        self.assertEqual(out['initial']['reachable_nodes'], [0, 1, 2, 3, 5, 6])
        self.assertTrue(out['graph_feasibility']['possible'])
        self.assertEqual(out['status'], 'SUCCESS')
        first = next(step for step in out['trace'] if step['candidate_metrics']['playable'])
        self.assertEqual(first['effect']['action'], 'edge')
        self.assertIn(first['effect']['edge'], ((2, 4), (4, 5)))
        self.assertTrue(first['accepted'])

    def test_shape_mutation_respects_generator_canvas(self):
        dungeon = random_dungeon(random.Random(42), grid_size=16)
        _, metrics = score_dungeon(dungeon)
        rng = Mock(wraps=random.Random(42))
        rng.choice.side_effect = ['shape', 'T' if dungeon['rooms'][0]['shape'] != 'T' else 'L']
        rng.randrange.return_value = 0
        rng.random.return_value = 0.0
        updated, _ = propose(dungeon, rng, metrics)
        self.assertEqual((updated['rooms'][0]['width'], updated['rooms'][0]['height']), (16, 16))

    def test_legacy_room_can_change_to_an_irregular_shape(self):
        dungeon = random_dungeon(random.Random(42))
        dungeon['rooms'][0] = {'walls': [], 'enemies': []}
        _, metrics = score_dungeon(dungeon)
        rng = Mock(wraps=random.Random(42))
        rng.choice.side_effect = ['shape', 'L']
        rng.randrange.return_value = 0
        rng.random.return_value = 0.9
        updated, _ = propose(dungeon, rng, metrics)
        self.assertGreaterEqual(updated['rooms'][0]['width'], 16)
        self.assertTrue(shortest_path(updated['rooms'][0]))

    def test_enemy_action_without_enemies_is_a_no_op(self):
        dungeon = random_dungeon(random.Random(42))
        for room in dungeon['rooms'].values():
            room['enemies'] = []
        _, metrics = score_dungeon(dungeon)
        for action in ('enemy_type', 'enemy_pos'):
            with self.subTest(action=action):
                rng = Mock()
                rng.choice.return_value = action
                candidate, effect = propose(dungeon, rng, metrics)
                self.assertEqual(candidate, dungeon)
                self.assertEqual(effect, {'action': action, 'no_op': 'no_enemies'})

    def test_budget_failure_is_not_structural(self):
        out = run_case(case='blocked', seed=42, steps=1)
        self.assertTrue(out['graph_feasibility']['possible'])
        self.assertEqual(out['reason'], 'budget_exhausted_without_playable_design')

    def test_unsupported_input(self):
        for kwargs in ({'case': 'unknown'}, {'case': 'unsupported'}, {'steps': 0},
                       {'steps': 10001}, {'steps': 2.5}, {'seed': 'bad'}, {'seed': True},
                       {'grid_size': 8}):
            with self.subTest(kwargs=kwargs):
                out = run_case(**kwargs)
                self.assertEqual(out['status'], 'INVALID_INPUT')
                self.assertEqual(out['evaluations'], 0)
                self.assertIsNone(out['dungeon'])

    def test_copy_on_write_and_mutation_validity(self):
        original = random_dungeon(random.Random(3))
        before = json.dumps(as_json(original), sort_keys=True)
        _, detail = score_dungeon(original)
        seen = set()
        rng = random.Random(5)
        for _ in range(100):
            updated, effect = propose(original, rng, detail)
            seen.add(effect['action'])
            self.assertTrue(BASE_EDGES <= updated['edges'])
            for i, room in updated['rooms'].items():
                walls = set(room['walls'])
                positions = [enemy['pos'] for enemy in room['enemies']]
                self.assertFalse(set(entrances(room)) & (walls | set(positions)))
                self.assertFalse(walls & set(positions))
                self.assertTrue((walls | set(positions)) <= walkable_floor(room))
                self.assertEqual(len(positions), len(set(positions)))
                self.assertEqual(len(positions), {'enemy': 4, 'miniboss': 2}.get(updated['kinds'][i], 0))
        self.assertEqual(seen, set(ACTIONS))
        self.assertEqual(json.dumps(as_json(original), sort_keys=True), before)

    def test_score_components_and_graph_shortcut(self):
        dungeon = random_dungeon(random.Random(42))
        dungeon['edges'] = set(BASE_EDGES)
        before, original = score_dungeon(dungeon)
        self.assertAlmostEqual(before, 0.72 * original['room_quality'] + 0.28 * original['map_quality'],
                               places=4)
        dungeon['edges'].add((2, 5))
        after, changed = score_dungeon(dungeon)
        self.assertLess(changed['mean_pair_distance'], original['mean_pair_distance'])
        self.assertEqual(changed['room_quality'], original['room_quality'])
        self.assertGreater(after, before)

    def test_metropolis_acceptance(self):
        self.assertEqual(acceptance(0, 0.1, random.Random(1)), (1.0, None, True))
        probability, draw, accepted = acceptance(-0.1, 0.1, random.Random(1))
        self.assertAlmostEqual(probability, math.exp(-1))
        self.assertLess(draw, probability)
        self.assertTrue(accepted)
        self.assertFalse(acceptance(-0.1, 0.1, random.Random(0))[2])

    def test_trace_actions_inspectable(self):
        out = run_case(seed=10, steps=100)
        self.assertEqual(set(out['available_actions']), set(ACTIONS))
        self.assertEqual(out['evaluations'] + out['repeat_mutations'] + out['no_ops'], 101)
        self.assertEqual(out['accepted'], sum(step['accepted'] for step in out['trace']))
        for step in out['trace']:
            self.assertIn(step['effect']['action'], ACTIONS)
            self.assertIn('rooms', step['candidate_metrics'])
            expected = step['candidate_score'] if step['accepted'] else step['previous_score']
            self.assertEqual(step['current_score'], expected)

    def test_cli_json_and_trace(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'result.json'
            trace = Path(directory) / 'trace.txt'
            command = [sys.executable, 'architect.py', '--steps', '10',
                       '--output', str(output), '--trace', str(trace)]
            subprocess.run(command, check=True, capture_output=True)
            result = json.loads(output.read_text(encoding='utf-8'))
            self.assertEqual(result['status'], 'SUCCESS')
            self.assertEqual(len(result['initial_dungeon']['rooms']), 7)
            self.assertEqual(len(result['dungeon']['rooms']), 7)
            self.assertGreaterEqual(result['elapsed_seconds'], 0)
            self.assertIn('BFS', trace.read_text(encoding='utf-8'))
            failed = subprocess.run(command + ['--seed', 'bad'], capture_output=True)
            self.assertEqual(failed.returncode, 2)
            self.assertEqual(json.loads(output.read_text(encoding='utf-8'))['status'], 'INVALID_INPUT')


if __name__ == '__main__':
    unittest.main()
