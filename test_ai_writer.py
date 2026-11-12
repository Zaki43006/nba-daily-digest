"""
test_ai_writer.py - Checks the AI safety nets, using a fake Gemini (no key needed).

Run all tests with:
    python -m unittest
"""

import json
import unittest
from unittest.mock import patch

import ai_writer
from ai_writer import check_headlines, check_summary, find_invented_numbers, parse_json_answer, polish

FACTS = "6 games were played.\nOrlando Magic beat Sacramento Kings 107-100. Best: Franz Wagner 33 pts."
HEADLINES = [
    "Sources: Injury-plagued Jazz lose Markkanen for at least 1 month",
    "What centers could the Lakers target on the trade market?",
]


class FakeResponse:
    def __init__(self, status_code, data=None):
        self.status_code = status_code
        self._data = data

    def json(self):
        return self._data


def gemini_says(answer: dict | str):
    """A fake successful Gemini reply containing this answer."""
    text = answer if isinstance(answer, str) else json.dumps(answer)
    return FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": text}]}}]})


class TestChecks(unittest.TestCase):

    def test_numbers_from_data_are_fine(self):
        self.assertEqual(find_invented_numbers("Wagner scored 33", FACTS), [])

    def test_made_up_number_is_caught(self):
        self.assertEqual(find_invented_numbers("Magic won by 7", FACTS), ["7"])

    def test_good_summary(self):
        self.assertEqual(check_summary("Franz Wagner scored 33 in a 6-game night.", FACTS),
                         "Franz Wagner scored 33 in a 6-game night.")

    def test_summary_with_invented_number(self):
        self.assertIsNone(check_summary("Magic won by 7.", FACTS))

    def test_headlines_wrong_count(self):
        self.assertIsNone(check_headlines(["only one"], HEADLINES))

    def test_headline_with_new_number(self):
        self.assertIsNone(check_headlines(["Markkanen out 6 weeks", "Lakers eye centers"], HEADLINES))

    def test_headline_keeping_its_number_is_fine(self):
        self.assertEqual(check_headlines(["Markkanen out at least 1 month", "Lakers eye centers"], HEADLINES),
                         ["Markkanen out at least 1 month", "Lakers eye centers"])

    def test_json_in_code_fence(self):
        self.assertEqual(parse_json_answer('```json\n{"summary": "hi"}\n```'), {"summary": "hi"})

    def test_bad_json(self):
        self.assertIsNone(parse_json_answer("not json"))


class TestPolish(unittest.TestCase):

    def test_no_key(self):
        self.assertEqual(polish(FACTS, HEADLINES, None, "m"), (None, None))

    def test_good_answer(self):
        answer = {"summary": "Franz Wagner's 33 led the way.",
                  "headlines": ["Markkanen out at least 1 month", "Lakers eye centers in trade market"]}
        with patch.object(ai_writer.requests, "post", return_value=gemini_says(answer)):
            summary, headlines = polish(FACTS, HEADLINES, "fake-key", "m")
        self.assertEqual(summary, "Franz Wagner's 33 led the way.")
        self.assertEqual(headlines[1], "Lakers eye centers in trade market")

    def test_bad_summary_keeps_good_headlines(self):
        answer = {"summary": "Magic won by 7.", "headlines": ["Markkanen out", "Lakers eye centers"]}
        with patch.object(ai_writer.requests, "post", return_value=gemini_says(answer)):
            summary, headlines = polish(FACTS, HEADLINES, "fake-key", "m")
        self.assertIsNone(summary)
        self.assertEqual(headlines, ["Markkanen out", "Lakers eye centers"])

    def test_api_error(self):
        with patch.object(ai_writer.requests, "post", return_value=FakeResponse(429)):
            self.assertEqual(polish(FACTS, HEADLINES, "fake-key", "m"), (None, None))

    def test_not_json(self):
        with patch.object(ai_writer.requests, "post", return_value=gemini_says("Sure! Here you go")):
            self.assertEqual(polish(FACTS, HEADLINES, "fake-key", "m"), (None, None))

    def test_ai_never_sees_links(self):
        sent = {}

        def fake_post(url, headers, json, timeout):
            sent["prompt"] = json["contents"][0]["parts"][0]["text"]
            return gemini_says({"summary": "ok", "headlines": ["a", "b"]})

        with patch.object(ai_writer.requests, "post", side_effect=fake_post):
            polish(FACTS, HEADLINES, "fake-key", "m")
        self.assertNotIn("http", sent["prompt"])


if __name__ == "__main__":
    unittest.main()
