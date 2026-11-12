"""
test_schedule.py - Checks the must-watch scoring and time formatting.

Run all tests with:
    python -m unittest
"""

import unittest
from datetime import datetime, timezone

from schedule import format_time, pick_must_watch, watch_score, win_pct
from scores import STATUS_FINAL, STATUS_NOT_STARTED


def team(abbr, wins, losses):
    return {"abbr": abbr, "wins": wins, "losses": losses}


def game(away, home, status=STATUS_NOT_STARTED):
    return {"away": away, "home": home, "status": status, "status_text": "", "tv": ""}


class TestSchedule(unittest.TestCase):

    def test_win_pct(self):
        self.assertAlmostEqual(win_pct(team("A", 3, 1)), 0.75)
        self.assertEqual(win_pct(team("A", 0, 0)), 0.5)  # no games yet

    def test_perfect_game_scores_100(self):
        # Two unbeaten teams: quality 60 + closeness 40
        self.assertAlmostEqual(watch_score(game(team("A", 5, 0), team("B", 5, 0))), 100)

    def test_good_close_game_beats_mismatch(self):
        close = game(team("BOS", 9, 2), team("OKC", 9, 2))
        mismatch = game(team("SAC", 1, 10), team("OKC", 9, 2))
        self.assertIs(pick_must_watch([mismatch, close]), close)

    def test_finished_games_are_ignored(self):
        done = game(team("A", 9, 1), team("B", 9, 1), status=STATUS_FINAL)
        upcoming = game(team("C", 2, 8), team("D", 3, 7))
        self.assertIs(pick_must_watch([done, upcoming]), upcoming)

    def test_no_games(self):
        self.assertIsNone(pick_must_watch([]))

    def test_format_time_in_eastern(self):
        # 00:30 UTC on Nov 12 is 7:30 PM Eastern on Nov 11
        start = datetime(2026, 11, 12, 0, 30, tzinfo=timezone.utc)
        self.assertEqual(format_time(start), "7:30 PM ET")
        self.assertEqual(format_time(None), "TBD")


if __name__ == "__main__":
    unittest.main()
