"""
test_game_score.py - Automatic checks that the Game Score math is right.

Run with:
    python -m unittest

unittest comes with Python, so there's nothing to install. Each test
gives the code an input where we already know the right answer
(worked out by hand) and checks the code gets the same answer.
"""

import unittest

from game_score import calculate_game_score, rank_performances


def make_player(name="Test Player", **stats):
    """Build a player dict with every stat at 0, then fill in what we pass."""
    player = {
        "name": name, "team": "TST",
        "pts": 0, "fgm": 0, "fga": 0, "ftm": 0, "fta": 0,
        "oreb": 0, "dreb": 0, "reb": 0, "ast": 0, "stl": 0,
        "blk": 0, "pf": 0, "tov": 0,
    }
    player.update(stats)
    return player


class TestGameScore(unittest.TestCase):

    def test_known_stat_line(self):
        # 30 pts, 12-20 FG, 4-5 FT, 2 OREB, 6 DREB, 5 AST, 2 STL, 1 BLK, 3 PF, 2 TO
        # By hand: 30 + 4.8 - 14 - 0.4 + 1.4 + 1.8 + 2 + 3.5 + 0.7 - 1.2 - 2 = 26.6
        player = make_player(pts=30, fgm=12, fga=20, ftm=4, fta=5, oreb=2,
                             dreb=6, ast=5, stl=2, blk=1, pf=3, tov=2)
        self.assertAlmostEqual(calculate_game_score(player), 26.6, places=1)

    def test_empty_stat_line_is_zero(self):
        self.assertEqual(calculate_game_score(make_player()), 0)

    def test_inefficient_scorer_ranks_lower(self):
        # Same points, but one needed way more shots
        efficient = make_player("Efficient", pts=28, fgm=11, fga=16)
        chucker = make_player("Chucker", pts=28, fgm=11, fga=30)
        top = rank_performances([chucker, efficient], top_n=2)
        self.assertEqual(top[0]["name"], "Efficient")

    def test_top_n_limits_results(self):
        players = [make_player(f"P{i}", pts=i) for i in range(10)]
        self.assertEqual(len(rank_performances(players, top_n=5)), 5)

    def test_empty_list(self):
        self.assertEqual(rank_performances([]), [])


if __name__ == "__main__":
    unittest.main()
