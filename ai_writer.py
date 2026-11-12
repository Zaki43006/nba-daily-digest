"""
ai_writer.py - Uses Google Gemini for two small writing jobs:

    1. A one-sentence summary of last night ("Franz Wagner (33 pts) and ...")
    2. Shorter, cleaner versions of the news headlines

Everything else (layout, scores, links) is done in Python by digest.py.
The AI never sees a single link, so it can't break one.

We ask Gemini to answer in JSON, a fixed structure Python can read:
    {"summary": "...", "headlines": ["...", "...", "..."]}

Then we check its answer before using it:
    - every number in the summary must appear in our facts
    - every number in a headline must appear in that original headline
    - we must get back exactly as many headlines as we sent
If a check fails, we use our own summary / the original headlines instead.
"""

import json
import re
import time

import requests

from config import GEMINI_TIMEOUT_SECONDS

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

INSTRUCTIONS = """You help write a short daily NBA digest for one fan.
You get FACTS about last night's games and a numbered list of news HEADLINES.

Reply with JSON only, in exactly this shape:
{"summary": "...", "headlines": ["...", "..."]}

summary:
- ONE sentence, at most 25 words, like a sports news lead.
- Pick the 1 or 2 most interesting things (usually the top performance and
  one notable win). Do NOT list every game or every player.
- Use only facts given. Only use numbers exactly as they appear in the FACTS.
  Never calculate new numbers (no margins, totals or averages).

headlines:
- REWRITE every headline shorter: at most 8 words, plain and direct.
  Remove filler like "Sources:", "What", "could", "exactly", "quietly".
- Same order and the same count as the HEADLINES you were given.
- Keep the meaning. Don't add facts or numbers that aren't in that headline.

Examples (made-up, only to show the style):
summary GOOD: "Trae Young's 41 points lifted the Hawks, while the Celtics won their fifth straight."
summary BAD:  "Five games featured Trae Young, Jayson Tatum, Luka Doncic and Joel Embiid."
headline: "Sources: Hawks are exploring trades for veteran guard ahead of deadline"
       -> "Hawks exploring trades for veteran guard"
headline: "What could the Knicks do with their extra second-round picks this year?"
       -> "Knicks weighing options for extra second-rounders"
"""

MAX_SUMMARY_LENGTH = 220
MAX_HEADLINE_LENGTH = 90


def call_gemini(prompt: str, api_key: str, model: str) -> str | None:
    """Send the prompt to Gemini and return its text, or None if it failed."""
    url = GEMINI_URL.format(model=model)

    # The key goes in a header, not in the URL. URLs often end up in logs
    # and error messages; headers usually don't.
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}

    body = {
        "system_instruction": {"parts": [{"text": INSTRUCTIONS}]},
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.3,                      # less "creative", sticks to the facts
            "responseMimeType": "application/json",  # ask for JSON back
        },
    }

    print(f"Asking Gemini ({model}) for the summary and headlines...")
    started = time.perf_counter()
    try:
        response = requests.post(url, headers=headers, json=body, timeout=GEMINI_TIMEOUT_SECONDS)
    except requests.exceptions.Timeout:
        print(f"AI warning: Gemini took longer than {GEMINI_TIMEOUT_SECONDS}s.")
        return None
    except requests.exceptions.RequestException as error:
        print(f"AI warning: couldn't connect to Gemini ({type(error).__name__}).")
        return None
    print(f"Gemini answered in {time.perf_counter() - started:.1f}s.")

    # Turn common error codes into messages that say what to do
    if response.status_code != 200:
        hints = {
            400: "the request or API key format was rejected",
            403: "the API key is wrong or doesn't have access",
            404: f"model '{model}' wasn't found - check GEMINI_MODEL in config.py",
            429: "rate limit hit (too many requests) - try again later",
        }
        hint = hints.get(response.status_code, "unexpected error")
        print(f"AI warning: Gemini returned {response.status_code}: {hint}.")
        return None

    try:
        data = response.json()
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(part.get("text", "") for part in parts).strip()
    except (ValueError, KeyError, IndexError, TypeError):
        # Can happen if Gemini blocked the answer or the format changed
        print("AI warning: Gemini's answer wasn't in the expected format.")
        return None

    return text or None


def _numbers_in(text: str) -> set[str]:
    """All numbers in a piece of text, like {"117", "85", "27.3"}."""
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def find_invented_numbers(ai_text: str, source_text: str) -> list[str]:
    """Numbers the AI wrote that don't appear anywhere in our data."""
    return sorted(_numbers_in(ai_text) - _numbers_in(source_text), key=float)


def parse_json_answer(text: str) -> dict | None:
    """Read Gemini's JSON. Also handles it being wrapped in ```json ... ```."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        data = json.loads(text)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def check_summary(summary, facts: str) -> str | None:
    """Return the summary if it passes every check, otherwise None."""
    if not isinstance(summary, str) or not summary.strip():
        return None
    summary = summary.strip()
    if len(summary) > MAX_SUMMARY_LENGTH:
        print("AI warning: summary too long, using our own.")
        return None
    invented = find_invented_numbers(summary, facts)
    if invented:
        print(f"AI warning: summary has numbers not in the data {invented}, using our own.")
        return None
    return summary


def check_headlines(new_headlines, originals: list[str]) -> list[str] | None:
    """Return the new headlines if they pass every check, otherwise None."""
    if not isinstance(new_headlines, list) or len(new_headlines) != len(originals):
        print("AI warning: didn't get one headline back per story, using the originals.")
        return None
    cleaned = []
    for new, original in zip(new_headlines, originals):
        if not isinstance(new, str) or not new.strip() or len(new) > MAX_HEADLINE_LENGTH:
            print("AI warning: a headline was empty or too long, using the originals.")
            return None
        if find_invented_numbers(new, original):
            print(f"AI warning: a headline had numbers not in the original ({new!r}), using the originals.")
            return None
        cleaned.append(new.strip())
    return cleaned


def polish(facts: str, headlines: list[str], api_key: str | None, model: str) -> tuple[str | None, list[str] | None]:
    """Ask Gemini for a summary and short headlines.

    Returns (summary, headlines). Either one is None if the AI failed or
    its answer didn't pass the checks - the caller then uses its own version.
    """
    if not api_key:
        print("AI note: no GEMINI_API_KEY set, using our own summary and the original headlines.")
        return None, None

    numbered = "\n".join(f"{i}. {h}" for i, h in enumerate(headlines, start=1)) or "(none)"
    answer = call_gemini(f"FACTS:\n{facts}\n\nHEADLINES:\n{numbered}", api_key, model)
    if answer is None:
        return None, None

    data = parse_json_answer(answer)
    if data is None:
        print("AI warning: Gemini's answer wasn't valid JSON.")
        return None, None

    summary = check_summary(data.get("summary"), facts)
    new_headlines = check_headlines(data.get("headlines"), headlines) if headlines else []
    return summary, new_headlines
