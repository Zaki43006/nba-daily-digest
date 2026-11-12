"""
scores.py - Gets NBA game scores for a given date.

Where the data comes from:
    ESPN's public scoreboard API (site.api.espn.com). It's the same data
    that ESPN's own scoreboard page loads. It needs no API key and it
    works from cloud servers like GitHub Actions.

    We first tried the NBA's own sites, but stats.nba.com blocks cloud
    servers and cdn.nba.com blocked our script with "403 Forbidden".

You ask for one date, and ESPN sends back every game on that date.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from espn_api import get_json, to_int

# NBA game dates are based on US Eastern time.
EASTERN = ZoneInfo("America/New_York")

# Our own simple status numbers (ESPN uses words, we turn them into these)
STATUS_NOT_STARTED = 1
STATUS_LIVE = 2
STATUS_FINAL = 3


def get_yesterday_eastern() -> date:
    """Return yesterday's date in Eastern time.

    GitHub Actions runs on UTC time, so date.today() could give the
    wrong day. Asking for the time in a specific timezone fixes that.
    """
    now_eastern = datetime.now(EASTERN)
    return now_eastern.date() - timedelta(days=1)


def fetch_scoreboard(target: date) -> dict | None:
    """Download ESPN's scoreboard for one date.

    Returns the JSON as a Python dict, or None if anything went wrong.
    """
    # This becomes "?dates=20261110" at the end of the URL
    return get_json("scoreboard", params={"dates": target.strftime("%Y%m%d")})


def _simplify_team(competitor: dict) -> dict:
    """Keep only the team fields we care about, with simple names."""
    team = competitor.get("team") or {}

    # The overall record comes as text like "6-4"
    wins, losses = None, None
    for record in competitor.get("records") or []:
        if record.get("type") == "total" or record.get("name") == "overall":
            parts = (record.get("summary") or "").split("-")
            if len(parts) == 2:
                wins, losses = to_int(parts[0]), to_int(parts[1])
            break

    return {
        "id": team.get("id"),
        "name": team.get("displayName", ""),
        "abbr": team.get("abbreviation", "???"),
        "score": to_int(competitor.get("score")),
        "wins": wins,
        "losses": losses,
    }


def _parse_start_time(text: str | None) -> datetime | None:
    """Turn ESPN's start time like "2026-11-12T00:30Z" into a datetime.

    The "Z" means UTC. We swap it for "+00:00", which Python understands.
    """
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def _national_tv(competition: dict) -> str:
    """Get the national TV channels, like "ESPN" or "TNT"."""
    channels = []
    for broadcast in competition.get("broadcasts") or []:
        if broadcast.get("market") not in (None, "national"):
            continue  # skip local channels
        for name in broadcast.get("names") or []:
            if name not in channels:
                channels.append(name)
    return ", ".join(channels)


def _simplify_game(event: dict) -> dict:
    """Turn one raw ESPN game record into a small, clean dict."""
    status_type = (event.get("status") or {}).get("type") or {}

    # ESPN says "pre", "in" or "post". "completed" is only True for
    # games that really finished (a postponed game is "post" but not completed).
    if status_type.get("completed"):
        status = STATUS_FINAL
    elif status_type.get("state") == "in":
        status = STATUS_LIVE
    else:
        status = STATUS_NOT_STARTED

    competitions = event.get("competitions") or [{}]
    competition = competitions[0]
    competitors = competition.get("competitors") or []

    away, home = {}, {}
    for competitor in competitors:
        if competitor.get("homeAway") == "home":
            home = competitor
        else:
            away = competitor

    return {
        "game_id": event.get("id"),  # needed in Phase 2 for box scores
        "status": status,
        "status_text": (status_type.get("shortDetail") or "").strip(),
        "start_time": _parse_start_time(event.get("date")),
        "tv": _national_tv(competition),
        "away": _simplify_team(away),
        "home": _simplify_team(home),
    }


def get_games_on(target: date, scoreboard: dict | None = None) -> list[dict] | None:
    """Return a list of games played on the target date.

    Returns:
        a list of games (can be empty if there were no games), or
        None if the data could not be downloaded.

    The difference matters: [] means "no games that day",
    None means "something broke".
    """
    if scoreboard is None:
        scoreboard = fetch_scoreboard(target)
    if scoreboard is None:
        return None

    return [_simplify_game(event) for event in scoreboard.get("events", [])]
