"""
main.py - The starting point of the NBA Daily Digest.

Run it with:
    python main.py                    (yesterday's games, posted to Discord)
    python main.py --date 2026-11-10  (any date, for testing)
    python main.py --no-ai            (skip the AI, use our own summary/headlines)
    python main.py --no-send          (don't post to Discord, just print)

How it works:
    1. Download everything (scores, box scores, standings, news, tonight's games)
    2. Ask Gemini for a one-line summary and shorter headlines (optional)
    3. Build the compact digest in Python (digest.py)
    4. Print it, and post it to Discord if a webhook URL is set

Warnings go straight to the console with print(), so they never end up
inside the digest itself.
"""

import argparse
import os
import sys
from datetime import date, timedelta

from dotenv import load_dotenv

from ai_writer import polish
from boxscores import fetch_player_stats
from config import (
    FAVOURITE_TEAM_KEYWORDS,
    FAVOURITE_TEAMS,
    GEMINI_MODEL,
    NEWS_COUNT,
    NEWS_FEEDS,
    NEWS_MAX_AGE_HOURS,
    TOP_PERFORMANCES_COUNT,
)
from digest import build_digest, clean_headline, default_summary, shorten, summary_facts
from discord_sender import send_to_discord
from news import fetch_news, pick_top_stories
from scores import STATUS_FINAL, get_games_on, get_yesterday_eastern
from standings import fetch_standings


def fetch_all_box_scores(games: list[dict]) -> dict:
    """Download the box score for every finished game, once.

    Returns a dict of {game_id: [player stats]}. Games whose box score
    failed to download are left out (and a warning is printed).
    """
    box_scores = {}
    for game in games:
        if game["status"] != STATUS_FINAL:
            continue  # no box score for postponed / unfinished games
        players = fetch_player_stats(game["game_id"])
        if players is None:
            print(f"Warning: no box score for {game['away']['abbr']} @ {game['home']['abbr']}.")
        else:
            box_scores[game["game_id"]] = players
    return box_scores


def main() -> int:
    # Read settings from the .env file (if there is one) into environment variables
    load_dotenv()

    # argparse reads options typed after "python main.py"
    parser = argparse.ArgumentParser(description="NBA Daily Digest")
    parser.add_argument("--date", help="Date to check, as YYYY-MM-DD (default: yesterday)")
    parser.add_argument("--no-ai", action="store_true", help="Skip the AI")
    parser.add_argument("--no-send", action="store_true", help="Don't post to Discord, just print")
    args = parser.parse_args()

    if args.date:
        try:
            target = date.fromisoformat(args.date)
        except ValueError:
            print(f"'{args.date}' is not a valid date. Use the format YYYY-MM-DD.")
            return 1
    else:
        target = get_yesterday_eastern()

    # 1. Download everything. Each download happens once.
    games = get_games_on(target)
    if games is None:
        print("Could not load the scores. Try again in a few minutes.")
        return 1  # non-zero = "something failed"

    box_scores = fetch_all_box_scores(games)
    standings = fetch_standings()                    # None if it fails
    tonight_games = get_games_on(target + timedelta(days=1))  # None if it fails
    roundup, failed_feeds = fetch_news(NEWS_FEEDS, max_age_hours=NEWS_MAX_AGE_HOURS)
    if failed_feeds:
        print(f"Warning: couldn't load news from {', '.join(failed_feeds)}.")
    articles = pick_top_stories(roundup, NEWS_COUNT, FAVOURITE_TEAM_KEYWORDS)

    # 2. AI: summary sentence + shorter headlines (None = use our own)
    originals = [a["title"] for a in articles]
    ai_summary, ai_headlines = (None, None)
    if not args.no_ai:
        facts = summary_facts(games, box_scores, TOP_PERFORMANCES_COUNT)
        ai_summary, ai_headlines = polish(facts, originals, os.getenv("GEMINI_API_KEY"), GEMINI_MODEL)

    summary = ai_summary or default_summary(games, box_scores)
    # Only count the AI's headlines as "by Gemini" if it actually changed them
    if ai_headlines == originals:
        ai_headlines = None
    headlines = [clean_headline(h) for h in (ai_headlines or [shorten(t) for t in originals])]
    stories = [{"headline": h, "link": a["link"]} for h, a in zip(headlines, articles)]

    # 3. Build the digest
    digest = build_digest(
        target, summary, games, box_scores, standings, tonight_games,
        stories, FAVOURITE_TEAMS, TOP_PERFORMANCES_COUNT,
    )

    print()
    print(digest)
    print()
    print(f"(Summary by: {'Gemini' if ai_summary else 'Python'} | "
          f"Headlines by: {'Gemini' if ai_headlines else 'original'} | {len(digest)} characters)")

    # 4. Send it
    if args.no_send:
        return 0
    webhook_url = os.getenv("DISCORD_WEBHOOK_URL")
    if not webhook_url:
        print("Discord note: no DISCORD_WEBHOOK_URL set, so nothing was sent.")
        return 0
    if not send_to_discord(digest, webhook_url):
        return 1  # tell GitHub Actions (Phase 8) that the run failed
    return 0  # zero = "everything worked"


if __name__ == "__main__":
    # This line only runs when you start this file directly,
    # not when another file imports it.
    sys.exit(main())
