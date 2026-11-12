"""
boxscores.py - Gets every player's stat line for one game.

Uses ESPN's "summary" endpoint, which has the full box score for a game.
We ask for it with the game_id we saved in Phase 1.

In ESPN's data, each player's stats come as a list of text values like
    ["34", "10-19", "2-5", "6-7", "1", "5", "6", "9", ...]
plus a separate list of labels saying what each value is:
    ["MIN", "FG", "3PT", "FT", "OREB", "DREB", "REB", "AST", ...]
We pair them up and turn them into a dict with clear names.
"""

from espn_api import get_json, to_int

# Labels that hold "made-attempted" values like "10-19"
MADE_ATTEMPTED = {
    "FG": ("fgm", "fga"),    # field goals
    "3PT": ("fg3m", "fg3a"), # three-pointers
    "FT": ("ftm", "fta"),    # free throws
}

# Labels that hold a single number
SINGLE_VALUE = {
    "OREB": "oreb",  # offensive rebounds
    "DREB": "dreb",  # defensive rebounds
    "REB": "reb",    # total rebounds
    "AST": "ast",    # assists
    "STL": "stl",    # steals
    "BLK": "blk",    # blocks
    "TO": "tov",     # turnovers
    "PF": "pf",      # personal fouls
    "PTS": "pts",    # points
}


def _split_made_attempted(text: str) -> tuple[int, int]:
    """Turn "10-19" into (10, 19). Bad or empty values become (0, 0)."""
    parts = (text or "").split("-")
    if len(parts) != 2:
        return 0, 0
    return to_int(parts[0]) or 0, to_int(parts[1]) or 0


def _parse_player(labels: list[str], raw_stats: list[str], name: str, team: str) -> dict:
    """Turn one player's raw stat list into a clean dict."""
    values = dict(zip(labels, raw_stats))  # {"MIN": "34", "FG": "10-19", ...}

    player = {"name": name, "team": team, "minutes": values.get("MIN", "0")}

    for label, (made_key, attempted_key) in MADE_ATTEMPTED.items():
        made, attempted = _split_made_attempted(values.get(label))
        player[made_key] = made
        player[attempted_key] = attempted

    for label, key in SINGLE_VALUE.items():
        player[key] = to_int(values.get(label)) or 0

    return player


def parse_boxscore(summary: dict) -> list[dict]:
    """Pull every player who played out of ESPN's summary data."""
    players = []

    # boxscore -> players is a list with one entry per team
    for team_block in (summary.get("boxscore") or {}).get("players") or []:
        team = (team_block.get("team") or {}).get("abbreviation", "???")

        for stat_group in team_block.get("statistics") or []:
            labels = stat_group.get("labels") or stat_group.get("names") or []
            if not labels:
                continue

            for entry in stat_group.get("athletes") or []:
                raw_stats = entry.get("stats") or []
                # Skip players who didn't play (DNP) or have missing data
                if entry.get("didNotPlay") or len(raw_stats) != len(labels):
                    continue
                name = (entry.get("athlete") or {}).get("displayName", "Unknown")
                players.append(_parse_player(labels, raw_stats, name, team))

    return players


def fetch_player_stats(game_id: str) -> list[dict] | None:
    """Get the stat lines for every player in one game.

    Returns a list of player dicts, or None if the download failed.
    """
    summary = get_json("summary", params={"event": game_id})
    if summary is None:
        return None
    return parse_boxscore(summary)
