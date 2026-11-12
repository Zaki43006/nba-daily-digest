"""
schedule.py - Tonight's games and the "must-watch" pick.

How the must-watch game is picked (all in Python, no AI):
    Every game gets a "watch score" out of 100, built from two things:

    1. Quality (up to 60 points): how good both teams are.
       We add up both teams' win % (each 0 to 1, so the total is 0 to 2)
       and multiply by 30.

    2. Closeness (up to 40 points): how evenly matched they are.
       The smaller the gap between their win %, the more points.
       Two teams with the same record get the full 40.

    The game with the highest watch score is the must-watch.
    Your favourite teams don't get extra points, so the pick is fair.
    (Their games show up in the "Your teams" section anyway.)
"""

from datetime import datetime

from scores import EASTERN, STATUS_NOT_STARTED

QUALITY_WEIGHT = 30    # max 60, since two win % add up to at most 2
CLOSENESS_WEIGHT = 40  # max 40


def win_pct(team: dict) -> float:
    """A team's win %, from 0.0 to 1.0. Teams with no games count as .500."""
    wins = team.get("wins") or 0
    losses = team.get("losses") or 0
    games = wins + losses
    if games == 0:
        return 0.5
    return wins / games


def watch_score(game: dict) -> float:
    """Score a game from 0 to 100 based on team quality and closeness."""
    away_pct = win_pct(game["away"])
    home_pct = win_pct(game["home"])
    quality = (away_pct + home_pct) * QUALITY_WEIGHT
    closeness = (1 - abs(away_pct - home_pct)) * CLOSENESS_WEIGHT
    return quality + closeness


def pick_must_watch(games: list[dict]) -> dict | None:
    """Return the upcoming game with the highest watch score, or None."""
    upcoming = [g for g in games if g["status"] == STATUS_NOT_STARTED]
    if not upcoming:
        return None
    return max(upcoming, key=watch_score)


def format_time(start: datetime | None) -> str:
    """Turn a start time into "7:30 PM ET".

    We use %I (hour with a leading zero, like "07") and remove the zero
    ourselves, because the no-zero code (%-I) doesn't work on Windows.
    """
    if start is None:
        return "TBD"
    local = start.astimezone(EASTERN)
    return local.strftime("%I:%M %p").lstrip("0") + " ET"
