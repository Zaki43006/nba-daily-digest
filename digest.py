"""
digest.py - Builds the compact digest message for Discord.

All the layout lives here, in plain Python, so it looks the same every day.
The AI (ai_writer.py) only supplies the one-line summary at the top and
shorter news headlines - and if it fails, we use our own versions instead.

Example of what this builds:

    🏀 **NBA Digest · Tue Nov 10**
    Franz Wagner (33 pts) and Paul George (36 pts) led a 6-game night.

    **Scores**
    NY 117-85 MIL · Towns 21p 16r
    ...
"""

import re
from datetime import date

from game_score import rank_performances
from schedule import format_time, pick_must_watch
from scores import EASTERN, STATUS_FINAL, STATUS_NOT_STARTED

NAME_SUFFIXES = {"Jr.", "Sr.", "II", "III", "IV"}


# ---------- small helpers ----------

def ordinal(n: int) -> str:
    """1 -> "1st", 2 -> "2nd", 11 -> "11th", 23 -> "23rd"."""
    if 10 <= n % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def last_name(full_name: str) -> str:
    """"Karl-Anthony Towns" -> "Towns", "Jaren Jackson Jr." -> "Jackson"."""
    parts = full_name.split()
    while len(parts) > 1 and parts[-1] in NAME_SUFFIXES:
        parts.pop()
    return parts[-1] if parts else full_name


def nickname(full_team_name: str) -> str:
    """"Dallas Mavericks" -> "Mavericks"."""
    return full_team_name.split()[-1] if full_team_name else ""


def short_stats(player: dict) -> str:
    """Points always, plus rebounds/assists only if 10 or more: "Towns 21p 16r"."""
    text = f"{last_name(player['name'])} {player['pts']}p"
    if player["reb"] >= 10:
        text += f" {player['reb']}r"
    if player["ast"] >= 10:
        text += f" {player['ast']}a"
    return text


def clean_headline(text: str) -> str:
    """Remove filler at the start, like "Sources: " or "Report: "."""
    return re.sub(r"^(sources?|report|breaking)\s*:\s*", "", text.strip(), flags=re.IGNORECASE)


def shorten(text: str, max_length: int = 70) -> str:
    """Cut long text at a word boundary and add "…"."""
    if len(text) <= max_length:
        return text
    return text[:max_length].rsplit(" ", 1)[0].rstrip(",:;-") + "…"


def _record(team: dict) -> str:
    if team.get("wins") is None or team.get("losses") is None:
        return "?-?"
    return f"{team['wins']}-{team['losses']}"


def _find_game(abbr: str, games: list[dict] | None) -> dict | None:
    for game in games or []:
        if abbr in (game["away"]["abbr"], game["home"]["abbr"]):
            return game
    return None


def _winner_loser(game: dict) -> tuple[dict, dict]:
    away, home = game["away"], game["home"]
    if (away["score"] or 0) > (home["score"] or 0):
        return away, home
    return home, away


def best_player(game: dict, box_scores: dict, abbr: str) -> dict | None:
    """The best player (by Game Score) on one team in one game."""
    players = [p for p in box_scores.get(game["game_id"]) or [] if p["team"] == abbr]
    top = rank_performances(players, top_n=1)
    return top[0] if top else None


# ---------- sections ----------

def score_line(game: dict, box_scores: dict) -> str:
    """"NY 117-85 MIL · Towns 21p 16r" (winner first)."""
    if game["status"] != STATUS_FINAL:
        return f"{game['away']['abbr']} @ {game['home']['abbr']} · {game['status_text'] or 'no result'}"

    winner, loser = _winner_loser(game)
    line = f"{winner['abbr']} {winner['score']}-{loser['score']} {loser['abbr']}"
    star = best_player(game, box_scores, winner["abbr"])
    if star:
        line += f" · {short_stats(star)}"
    return line


def scores_section(games: list[dict], box_scores: dict) -> list[str]:
    return ["**Scores**"] + [score_line(game, box_scores) for game in games]


def top_section(box_scores: dict, count: int) -> list[str]:
    all_players = [p for players in box_scores.values() for p in players]
    top = rank_performances(all_players, top_n=count)
    if not top:
        return []
    lines = [f"**Top {len(top)} (Game Score)**"]
    for rank, p in enumerate(top, start=1):
        lines.append(
            f"{rank}. {p['name']} {p['team']} · {p['pts']}p {p['reb']}r {p['ast']}a · {p['game_score']:.1f}"
        )
    return lines


def team_line(abbr: str, standings: dict | None, games: list[dict], tonight_games: list[dict] | None) -> str:
    """"Raptors 5-5 · 6th East · L1 · vs BOS tonight 7:00 PM"."""
    info = (standings or {}).get(abbr)
    last_game = _find_game(abbr, games)
    next_game = _find_game(abbr, tonight_games)

    # Team nickname, from the standings or from a game
    full_name = info["name"] if info else ""
    for game in (last_game, next_game):
        if not full_name and game:
            full_name = game["home"]["name"] if game["home"]["abbr"] == abbr else game["away"]["name"]
    parts = [nickname(full_name) or abbr]

    if info and info["wins"] is not None:
        parts[0] += f" {info['wins']}-{info['losses']}"
        parts.append(f"{ordinal(info['seed'])} {info['conference']}")
        if info["streak"]:
            parts.append(info["streak"])
    else:
        parts.append("standings unavailable")

    if last_game:
        is_home = last_game["home"]["abbr"] == abbr
        us, them = (last_game["home"], last_game["away"]) if is_home else (last_game["away"], last_game["home"])
        where = "vs" if is_home else "@"
        if last_game["status"] == STATUS_FINAL:
            result = "W" if (us["score"] or 0) > (them["score"] or 0) else "L"
            parts.append(f"{result} {us['score']}-{them['score']} {where} {them['abbr']}")
        else:
            parts.append(f"{where} {them['abbr']}: {last_game['status_text']}")

    if next_game:
        is_home = next_game["home"]["abbr"] == abbr
        them = next_game["away"] if is_home else next_game["home"]
        where = "vs" if is_home else "@"
        parts.append(f"{where} {them['abbr']} tonight {format_time(next_game.get('start_time'))}")

    if not last_game and not next_game:
        parts.append("off last night")

    return " · ".join(parts)


def teams_section(favourites: list[str], standings, games, tonight_games) -> list[str]:
    return ["**Your teams**"] + [team_line(t, standings, games, tonight_games) for t in favourites]


def news_section(stories: list[dict]) -> list[str]:
    """Each story is {"headline": ..., "link": ...}. [text](link) makes the text clickable."""
    if not stories:
        return []
    return ["**News**"] + [f"• [{s['headline']}]({s['link']})" for s in stories]


def short_time(start) -> str:
    """"7 PM" for on-the-hour times, "9:30 PM" otherwise (Eastern time)."""
    if start is None:
        return "TBD"
    local = start.astimezone(EASTERN)
    text = local.strftime("%I:%M %p").lstrip("0")  # %-I doesn't work on Windows
    return text.replace(":00", "")


def tonight_section(tonight_games: list[dict] | None, favourites: list[str]) -> list[str]:
    """Tonight's games grouped by start time, then the must-watch pick."""
    if tonight_games is None:
        return ["**Tonight** · schedule unavailable"]
    if not tonight_games:
        return ["**Tonight** · no games"]

    # Earliest first; games with no start time go last
    games = sorted(tonight_games,
                   key=lambda g: g["start_time"].timestamp() if g.get("start_time") else float("inf"))

    # Group the games by start time: {"7 PM": ["WSH@IND", ...], ...}
    groups = {}
    for game in games:
        matchup = f"{game['away']['abbr']}@{game['home']['abbr']}"
        if game["away"]["abbr"] in favourites or game["home"]["abbr"] in favourites:
            matchup = f"**{matchup}**"  # your team's game in bold
        if game["status"] != STATUS_NOT_STARTED:
            matchup += f" ({game['status_text'] or 'no result'})"  # e.g. postponed
        groups.setdefault(short_time(game.get("start_time")), []).append(matchup)

    lines = [f"**Tonight** · {len(games)} games (ET)"]
    for time_text, matchups in groups.items():
        lines.append(f"{time_text}: {', '.join(matchups)}")

    pick = pick_must_watch(games)
    if pick:
        away, home = pick["away"], pick["home"]
        records = (f"both {_record(away)}" if _record(away) == _record(home)
                   else f"{_record(away)} vs {_record(home)}")
        lines.append(f"⭐ Must-watch: {away['abbr']} @ {home['abbr']} "
                     f"{short_time(pick.get('start_time'))} ({records})")
    return lines


# ---------- summary ----------

def default_summary(games: list[dict], box_scores: dict) -> str:
    """Our own one-line summary, used when the AI isn't available."""
    finished = [g for g in games if g["status"] == STATUS_FINAL]
    if not finished:
        return "No games last night."
    all_players = [p for players in box_scores.values() for p in players]
    top = rank_performances(all_players, top_n=1)
    if not top:
        return f"{len(finished)} games last night."
    p = top[0]
    return f"{p['name']} ({p['pts']} pts) led a {len(finished)}-game night."


def summary_facts(games: list[dict], box_scores: dict, top_count: int = 3) -> str:
    """The facts we give the AI so it can write the summary sentence."""
    finished = [g for g in games if g["status"] == STATUS_FINAL]
    lines = [f"{len(finished)} games were played."]
    for game in finished:
        winner, loser = _winner_loser(game)
        line = f"{winner['name']} beat {loser['name']} {winner['score']}-{loser['score']}."
        star = best_player(game, box_scores, winner["abbr"])
        if star:
            line += f" Best: {star['name']} {star['pts']} pts, {star['reb']} reb, {star['ast']} ast."
        lines.append(line)
    all_players = [p for players in box_scores.values() for p in players]
    for rank, p in enumerate(rank_performances(all_players, top_n=top_count), start=1):
        lines.append(f"Top performance #{rank}: {p['name']} ({p['team']}) {p['pts']} pts, "
                     f"{p['reb']} reb, {p['ast']} ast.")
    return "\n".join(lines)


# ---------- the whole digest ----------

def build_digest(
    target: date,
    summary: str,
    games: list[dict],
    box_scores: dict,
    standings: dict | None,
    tonight_games: list[dict] | None,
    stories: list[dict],
    favourites: list[str],
    top_count: int = 3,
) -> str:
    # target.day instead of %d, so it's "Nov 9" and not "Nov 09"
    header = f"🏀 **NBA Digest · {target:%a %b} {target.day}**"

    sections = [[header, summary]]
    if games:
        sections.append(scores_section(games, box_scores))
        sections.append(top_section(box_scores, top_count))
    sections.append(teams_section(favourites, standings, games, tonight_games))
    sections.append(news_section(stories))
    sections.append(tonight_section(tonight_games, favourites))

    # A blank line between sections; skip empty ones
    return "\n\n".join("\n".join(section) for section in sections if section)
