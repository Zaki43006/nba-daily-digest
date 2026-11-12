"""
espn_api.py - One shared function for talking to ESPN.

Both scores.py and boxscores.py need to download JSON from ESPN.
Instead of copying the same request + error handling code into both
files, it lives here once. If we ever need to change the timeout or
headers, we change it in one place.
"""

import requests

BASE_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"

# Standings live at a slightly different address on ESPN's server
STANDINGS_BASE_URL = "https://site.api.espn.com/apis/v2/sports/basketball/nba"

# Headers are extra info sent with a request. A User-Agent says what
# program is asking. Some servers block requests that don't have one.
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}

# Never wait forever. If the server doesn't answer in 15 seconds, give up.
TIMEOUT_SECONDS = 15


def get_json(path: str, params: dict | None = None, base_url: str = BASE_URL) -> dict | None:
    """Download JSON from an ESPN endpoint.

    path:     the end part of the URL, e.g. "scoreboard" or "summary"
    params:   the "?key=value" part, e.g. {"dates": "20261110"}
    base_url: the start of the URL (most endpoints use BASE_URL)

    Returns the JSON as a Python dict, or None if anything went wrong.
    """
    url = f"{base_url}/{path}"
    try:
        response = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()  # turns 403 / 404 / 500 errors into exceptions
        return response.json()       # turns the JSON text into a dict
    except requests.exceptions.Timeout:
        print(f"Error: ESPN took longer than {TIMEOUT_SECONDS}s to answer ({path}).")
    except requests.exceptions.HTTPError as error:
        print(f"Error: ESPN returned an error: {error}")
    except requests.exceptions.RequestException as error:
        # Covers no internet, DNS failure, connection refused, etc.
        print(f"Error: could not connect to ESPN: {error}")
    except ValueError:
        # The server answered, but not with valid JSON
        print(f"Error: ESPN sent back data that isn't valid JSON ({path}).")
    return None


def to_int(value) -> int | None:
    """ESPN sends numbers as text like "112". Turn that into the number 112.

    Returns None if the value is empty or not a number.
    """
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
