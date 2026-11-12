"""
list_models.py - Shows which Gemini models your API key can use.

Run it with:
    python list_models.py

Then copy one of the names it prints (a "flash" one is best: fast and
free-tier friendly) into GEMINI_MODEL in config.py.
"""

import os
import sys

import requests
from dotenv import load_dotenv

MODELS_URL = "https://generativelanguage.googleapis.com/v1beta/models"


def main() -> int:
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("No GEMINI_API_KEY found. Check your .env file.")
        return 1

    headers = {"x-goog-api-key": api_key}
    params = {"pageSize": 100}
    names = []

    # Google sends the list in pages. Keep asking until there's no next page.
    while True:
        try:
            response = requests.get(MODELS_URL, headers=headers, params=params, timeout=15)
        except requests.exceptions.RequestException as error:
            print(f"Couldn't connect to Google: {error}")
            return 1
        if response.status_code != 200:
            print(f"Google returned {response.status_code}. If it's 400 or 403, check your key.")
            return 1

        data = response.json()
        for model in data.get("models", []):
            # Only keep models that can write text (generateContent)
            if "generateContent" in model.get("supportedGenerationMethods", []):
                # Names look like "models/gemini-x-flash"; we only need the part after "models/"
                names.append(model["name"].removeprefix("models/"))

        page_token = data.get("nextPageToken")
        if not page_token:
            break
        params["pageToken"] = page_token

    if not names:
        print("No text models found for this key.")
        return 1

    print("Models your key can use for writing text:")
    for name in sorted(names):
        marker = "   <- good choice" if "flash" in name and "image" not in name and "tts" not in name else ""
        print(f"  {name}{marker}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
