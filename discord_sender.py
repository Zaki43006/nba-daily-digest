"""
discord_sender.py - Posts the digest to a Discord channel using a webhook.

What's a webhook?
    A secret URL that Discord gives you for one channel. Anything you
    POST to that URL shows up as a message in that channel. No bot,
    no login, no extra library - just one web request.

Two Discord rules we have to handle:
    1. A message can be at most 2000 characters. Our digest is longer,
       so we split it into several messages, at section breaks.
    2. Rate limits: if you post too fast, Discord answers 429 ("slow down")
       and tells you how long to wait. We wait and try again.

Security note:
    The webhook URL is a secret (anyone with it can post in your channel).
    It's read from an environment variable, and our error messages never
    print it.
"""

import time

import requests

DISCORD_LIMIT = 2000
TIMEOUT_SECONDS = 15
SUPPRESS_EMBEDS = 4  # Discord "flag" that stops big link previews under each message


def split_message(text: str, limit: int = DISCORD_LIMIT) -> list[str]:
    """Split text into chunks of at most `limit` characters.

    Tries to split between sections (blank lines) first, then between
    lines, and only cuts in the middle of a line if a single line is too long.
    """
    chunks = []
    current = ""

    def add(piece: str, separator: str) -> None:
        nonlocal current
        candidate = f"{current}{separator}{piece}" if current else piece
        if len(candidate) <= limit:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = piece

    for section in text.split("\n\n"):
        if len(section) <= limit:
            add(section, "\n\n")
            continue
        # Section too big: add it line by line
        for line in section.split("\n"):
            while len(line) > limit:  # a single giant line: cut it
                add(line[:limit], "\n")
                line = line[limit:]
            add(line, "\n")

    if current:
        chunks.append(current)
    return [chunk.strip() for chunk in chunks if chunk.strip()]


def _post(webhook_url: str, content: str) -> requests.Response | None:
    """Send one message. Returns the response, or None if the request failed."""
    body = {"content": content, "username": "NBA Digest", "flags": SUPPRESS_EMBEDS}
    try:
        return requests.post(webhook_url, json=body, timeout=TIMEOUT_SECONDS)
    except requests.exceptions.RequestException as error:
        # Print only the TYPE of error. The full message would include
        # the webhook URL, which is a secret.
        print(f"Discord error: couldn't connect ({type(error).__name__}).")
        return None


def send_to_discord(text: str, webhook_url: str) -> bool:
    """Post the digest, split into as many messages as needed.

    Returns True if every message was sent.
    """
    chunks = split_message(text)

    for number, chunk in enumerate(chunks, start=1):
        response = _post(webhook_url, chunk)

        # 429 = too many requests. Discord says how many seconds to wait.
        if response is not None and response.status_code == 429:
            try:
                wait = float(response.json().get("retry_after", 2))
            except ValueError:
                wait = 2
            print(f"Discord says slow down, waiting {wait:.1f}s...")
            time.sleep(wait)
            response = _post(webhook_url, chunk)

        if response is None:
            return False
        if response.status_code not in (200, 204):  # 204 = "OK, nothing to send back"
            hints = {
                401: "the webhook URL is wrong",
                404: "the webhook was deleted or the URL is wrong",
                400: "Discord rejected the message format",
            }
            print(f"Discord error {response.status_code}: {hints.get(response.status_code, 'unexpected error')}.")
            return False

        print(f"Sent message {number} of {len(chunks)} to Discord.")
        if number < len(chunks):
            time.sleep(1)  # small pause so we don't hit the rate limit

    return True
