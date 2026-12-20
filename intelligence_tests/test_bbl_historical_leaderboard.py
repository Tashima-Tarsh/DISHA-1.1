from itertools import combinations, permutations
import random
import unittest

from scripts.build_bbl_historical_leaderboard import rank_teams


class HistoricalLeaderboardTests(unittest.TestCase):
    def test_exact_relaxed_prefix_against_exhaustive(self):
        for seed in range(25):
            with self.subTest(seed=seed):
                rng = random.Random(seed)
                points = {str(i): rng.randint(-7, 20) for i in range(7)}
                expected = sorted(
                    (sum(points[i] for i in xi) + points[c] + 0.5 * points[v]
                     for xi in combinations(points, 4) for c, v in permutations(xi, 2)),
                    reverse=True,
                )
                actual = list(rank_teams(points, 999, 4))
                self.assertEqual([r["points"] for r in actual], expected)
                identities = {(tuple(r["player_ids"]), r["captain_id"], r["vice_id"]) for r in actual}
                self.assertEqual(len(identities), len(expected))
                self.assertEqual([r["position"] for r in actual], list(range(1, len(expected) + 1)))

    def test_exact_prefix_ties(self):
        points = {str(i): 7 for i in range(22)}
        result = list(rank_teams(points, 100))
        self.assertEqual(len(result), 100)
        self.assertEqual({r["rank"] for r in result}, {1})
        self.assertEqual({r["points"] for r in result}, {87.5})


if __name__ == "__main__":
    unittest.main()
