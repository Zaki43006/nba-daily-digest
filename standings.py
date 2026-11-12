"""
standings.py - Gets the current NBA standings from ESPN.

ESPN's standings data is split into two conferences (East and West).
Each team has a list of stats like this:
    [{"name": "wins", "value": 6.0, "displayValue": "6"},
     {"name": "streak", "displayValue": "W2"}, ...]
We turn that list into a dict so we can look stats up by name.
"""

from espn_api import STANDINGS_BASE_URL, get_json


def _stats_by_name(stats: list[dict]) -> dict:
    """Turn ESPN's list of stats into {"wins": {...}, "streak": {...}, ...}."""
    lookup = {}
    for stat in stats:
        # Some stats are labelled by "name", some by "type", so store both
        for label in (stat.get("name"), stat.get("type")):
            if label:
                lookup[label.lower()] = stat
    return lookup


def _number(lookup: dict, name: str) -> float | None:
    """Get a stat's number, or None if it's missing."""
    value = (lookup.get(name) or {}).get("value")
    return float(value) if isinstance(value, (int, float)) else None


def _text(lookup: dict, name: str) -> str | None:
    """Get a stat's display text (like "W2" or "7-3"), or None if it's missing."""
    stat = lookup.get(name) or {}
    return stat.get("displayValue") or stat.get("summary")


def parse_standings(data: dict) -> dict:
    """Turn ESPN's standings data into {"DAL": {...}, "TOR": {...}, ...}."""
    teams = {}

    for conference in data.get("children") or []:
        conf_name = conference.get("abbreviation") or conference.get("name", "")
        entries = (conference.get("standings") or {}).get("entries") or []

        conf_teams = []
        for entry in entries:
            team = entry.get("team") or {}
            stats = _stats_by_name(entry.get("stats") or [])
            wins = _number(stats, "wins")
            losses = _number(stats, "losses")
            conf_teams.append({
                "abbr": team.get("abbreviation", "???"),
                "name": team.get("displayName", ""),
                "conference": conf_name,
                "seed": _number(stats, "playoffseed"),
                "wins": int(wins) if wins is not None else None,
                "losses": int(losses) if losses is not None else None,
                "win_pct": _number(stats, "winpercent"),
                "games_behind": _text(stats, "gamesbehind"),
                "streak": _text(stats, "streak"),
                "last_ten": _text(stats, "lasttengames"),
                "ppg": _number(stats, "avgpointsfor"),
                "opp_ppg": _number(stats, "avgpointsagainst"),
            })

        # If ESPN didn't give a seed, work out the rank ourselves by win %
        conf_teams.sort(key=lambda t: t["win_pct"] or 0, reverse=True)
        for position, team in enumerate(conf_teams, start=1):
            if team["seed"] is None:
                team["seed"] = position
            team["seed"] = int(team["seed"])
            teams[team["abbr"]] = team

    return teams


def fetch_standings() -> dict | None:
    """Get the standings for every team, or None if the download failed."""
    data = get_json("standings", base_url=STANDINGS_BASE_URL)
    if data is None:
        return None
    return parse_standings(data)
