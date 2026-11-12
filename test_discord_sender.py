"""
test_discord_sender.py - Checks message splitting and sending, with a fake Discord.

Run all tests with:
    python -m unittest
"""

import unittest
from unittest.mock import patch

import discord_sender
from discord_sender import send_to_discord, split_message

SECRET_URL = "https://discord.com/api/webhooks/123/SECRET-TOKEN"


class FakeResponse:
    def __init__(self, status_code, data=None):
        self.status_code = status_code
        self._data = data or {}

    def json(self):
        return self._data


class TestSplit(unittest.TestCase):

    def test_short_text_is_one_message(self):
        self.assertEqual(split_message("hello\n\nworld"), ["hello\n\nworld"])

    def test_every_chunk_fits(self):
        sections = [f"**Section {i}**\n" + "x" * 300 for i in range(20)]
        chunks = split_message("\n\n".join(sections))
        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertLessEqual(len(chunk), 2000)

    def test_nothing_is_lost(self):
        sections = [f"Section {i} " + "y" * 500 for i in range(10)]
        text = "\n\n".join(sections)
        joined = "".join(split_message(text)).replace("\n", "")
        self.assertEqual(joined, text.replace("\n", ""))

    def test_splits_between_sections(self):
        a, b = "A" * 1500, "B" * 1500
        self.assertEqual(split_message(f"{a}\n\n{b}"), [a, b])

    def test_giant_line_is_cut(self):
        chunks = split_message("z" * 4500)
        self.assertEqual([len(c) for c in chunks], [2000, 2000, 500])


class TestSend(unittest.TestCase):

    def setUp(self):
        # Don't actually wait during tests
        patcher = patch.object(discord_sender.time, "sleep")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_success(self):
        with patch.object(discord_sender.requests, "post", return_value=FakeResponse(204)) as post:
            self.assertTrue(send_to_discord("hi", SECRET_URL))
        self.assertEqual(post.call_count, 1)

    def test_rate_limit_waits_and_retries(self):
        responses = [FakeResponse(429, {"retry_after": 0.5}), FakeResponse(204)]
        with patch.object(discord_sender.requests, "post", side_effect=responses) as post:
            self.assertTrue(send_to_discord("hi", SECRET_URL))
        self.assertEqual(post.call_count, 2)

    def test_bad_webhook_returns_false(self):
        with patch.object(discord_sender.requests, "post", return_value=FakeResponse(404)):
            self.assertFalse(send_to_discord("hi", SECRET_URL))

    def test_error_message_hides_the_url(self):
        error = discord_sender.requests.exceptions.ConnectionError(f"failed: {SECRET_URL}")
        with patch.object(discord_sender.requests, "post", side_effect=error), \
             patch("builtins.print") as fake_print:
            self.assertFalse(send_to_discord("hi", SECRET_URL))
        printed = " ".join(str(call) for call in fake_print.call_args_list)
        self.assertNotIn("SECRET-TOKEN", printed)


if __name__ == "__main__":
    unittest.main()
