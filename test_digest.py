"""
test_digest.py - Checks the compact digest layout, using made-up games.

Run all tests with:
    python -m unittest
"""

import unittest
from datetime import date, datetime, timezone

from digest import build_digest, clean_headline, default_summary, tonight_section, last_name, score_line, shorten, team_line
from scores import STATUS_FINAL, STATUS_NOT_STARTED


def team(abbr, name, score=None, wins=5, losses=5):
    return {"abbr": abbr, "name": name, "score": score, "wins": wins, "losses": losses}


def game(game_id, away, home, status=STATUS_FINAL, start=None):
    return {"game_id": game_id, "status": status, "status_text": "Final" if status == STATUS_FINAL else "",
            "away": away, "home": home, "start_time": start, "tv": ""}


def player(name, team_abbr, pts, reb, ast, fgm=10, fga=20):
    return {"name": name, "team": team_abbr, "pts": pts, "reb": reb, "ast": ast, "fgm": fgm, "fga": fga,
            "ftm": 0, "fta": 0, "oreb": 0, "dreb": reb, "stl": 0, "blk": 0, "pf": 0, "tov": 0}


GAME = game("1", team("MIL", "Milwaukee Bucks", 85), team("NY", "New York Knicks", 117))
BOX = {"1": [player("Karl-Anthony Towns", "NY", 21, 16, 3), player("Ryan Rollins", "MIL", 14, 5, 2)]}
STANDINGS = {"TOR": {"name": "Toronto Raptors", "wins": 5, "losses": 5, "seed": 6,
                     "conference": "East", "streak": "L1"}}
TONIGHT = [game("9", team("BOS", "Boston Celtics", wins=9, losses=2), team("TOR", "Toronto Raptors"),
                status=STATUS_NOT_STARTED, start=datetime(2026, 11, 12, 0, 0, tzinfo=timezone.utc))]


class TestDigest(unittest.TestCase):

    def test_score_line_winner_first(self):
        self.assertEqual(score_line(GAME, BOX), "NY 117-85 MIL · Towns 21p 16r")

    def test_last_name(self):
        self.assertEqual(last_name("Karl-Anthony Towns"), "Towns")
        self.assertEqual(last_name("Jaren Jackson Jr."), "Jackson")

    def test_team_playing_tonight(self):
        self.assertEqual(team_line("TOR", STANDINGS, [GAME], TONIGHT),
                         "Raptors 5-5 · 6th East · L1 · vs BOS tonight 7:00 PM ET")

    def test_team_off(self):
        standings = {"DAL": {"name": "Dallas Mavericks", "wins": 7, "losses": 4, "seed": 9,
                             "conference": "West", "streak": "W3"}}
        self.assertEqual(team_line("DAL", standings, [GAME], TONIGHT),
                         "Mavericks 7-4 · 9th West · W3 · off last night")

    def test_team_without_standings(self):
        self.assertIn("standings unavailable", team_line("TOR", None, [GAME], TONIGHT))

    def test_shorten(self):
        self.assertEqual(shorten("short"), "short")
        long = "word " * 30
        self.assertTrue(shorten(long).endswith("…"))
        self.assertLessEqual(len(shorten(long)), 71)

    def test_clean_headline(self):
        self.assertEqual(clean_headline("Sources: Jazz lose Markkanen"), "Jazz lose Markkanen")
        self.assertEqual(clean_headline("Lakers eye centers"), "Lakers eye centers")

    def test_default_summary(self):
        self.assertEqual(default_summary([GAME], BOX), "Karl-Anthony Towns (21 pts) led a 1-game night.")

    def test_whole_digest_fits_one_discord_message(self):
        stories = [{"headline": "Markkanen out at least a month", "link": "https://example.com/1"}]
        text = build_digest(date(2026, 11, 10), "Summary.", [GAME], BOX, STANDINGS, TONIGHT,
                            stories, ["DAL", "TOR"])
        self.assertTrue(text.startswith("🏀 **NBA Digest · Tue Nov 10**"))
        self.assertIn("• [Markkanen out at least a month](https://example.com/1)", text)
        self.assertLess(len(text), 2000)

    def test_tonight_grouped_by_time(self):
        def at(hour, minute):  # UTC times: 00:00 UTC = 7 PM Eastern
            return datetime(2026, 11, 12, hour, minute, tzinfo=timezone.utc)
        games = [
            game("a", team("BOS", "Boston Celtics", wins=9, losses=2), team("TOR", "Toronto Raptors"),
                 STATUS_NOT_STARTED, at(0, 0)),
            game("b", team("WSH", "Washington Wizards"), team("IND", "Indiana Pacers"),
                 STATUS_NOT_STARTED, at(0, 0)),
            game("c", team("GS", "Golden State Warriors", wins=8, losses=3),
                 team("HOU", "Houston Rockets", wins=8, losses=3), STATUS_NOT_STARTED, at(2, 30)),
        ]
        self.assertEqual(tonight_section(games, ["TOR"]), [
            "**Tonight** · 3 games (ET)",
            "7 PM: **BOS@TOR**, WSH@IND",
            "9:30 PM: GS@HOU",
            "⭐ Must-watch: GS @ HOU 9:30 PM (both 8-3)",
        ])

    def test_no_games_night(self):
        text = build_digest(date(2026, 11, 10), "No games last night.", [], {}, STANDINGS, [],
                            [], ["TOR"])
        self.assertNotIn("**Scores**", text)
        self.assertIn("**Tonight** · no games", text)


if __name__ == "__main__":
    unittest.main()
