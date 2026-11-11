import random
import unittest
from architect import random_dungeon, score_dungeon, optimize, shortest_path, ENTRY, EXIT

class ArchitectTests(unittest.TestCase):
    def test_path_is_contiguous(self):
        d = random_dungeon(random.Random(42))
        for room in d['rooms'].values():
            path = shortest_path(room)
            if path:
                self.assertEqual((path[0], path[-1]), (ENTRY, EXIT))
                for a, b in zip(path, path[1:]):
                    self.assertEqual(abs(a[0]-b[0])+abs(a[1]-b[1]), 1)

    def test_search_never_returns_worse_best(self):
        rng = random.Random(42)
        d = random_dungeon(rng)
        before, _ = score_dungeon(d)
        best, _ = optimize(d, rng, 150)
        after, _ = score_dungeon(best)
        self.assertGreaterEqual(after + 1e-10, before)

    def test_types(self):
        d = random_dungeon(random.Random(3))
        kinds = list(d['kinds'].values())
        self.assertEqual(kinds.count('treasure'), 1)
        self.assertEqual(kinds.count('miniboss'), 1)
        self.assertEqual(kinds.count('enemy'), 4)

if __name__ == '__main__':
    unittest.main()
