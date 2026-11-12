"""
test_news.py - Checks the news sorting, using made-up feeds (no internet needed).

Run all tests with:
    python -m unittest
"""

import unittest
from datetime import datetime, timezone

from unittest.mock import patch

import news
from news import build_news_roundup, categorize, is_nba_article, parse_feed

SAMPLE_RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>Test</title>
  <item><title><![CDATA[Raptors acquire guard in three-team trade]]></title>
        <link>https://example.com/1</link>
        <pubDate>Wed, 11 Nov 2026 08:00:00 EST</pubDate></item>
  <item><title>Mavericks star ruled out with ankle sprain</title>
        <link>https://example.com/2</link>
        <pubDate>Wed, 11 Nov 2026 07:00:00 EST</pubDate></item>
  <item><title>Old story from last week: team signs veteran</title>
        <link>https://example.com/3</link>
        <pubDate>Tue, 03 Nov 2026 07:00:00 EST</pubDate></item>
</channel></rss>"""

NOW = datetime(2026, 11, 11, 15, 0, tzinfo=timezone.utc)


class TestNews(unittest.TestCase):

    def test_parse_rss(self):
        articles = parse_feed(SAMPLE_RSS, "Test")
        self.assertEqual(len(articles), 3)
        self.assertEqual(articles[0]["title"], "Raptors acquire guard in three-team trade")
        self.assertEqual(articles[0]["link"], "https://example.com/1")

    def test_categorize(self):
        self.assertEqual(categorize("Lakers trade for star forward"), "Trades")
        self.assertEqual(categorize("Guard out indefinitely after surgery"), "Injuries")
        self.assertEqual(categorize("Celtics sign center to two-way deal"), "Signings & Moves")
        self.assertIsNone(categorize("Power rankings: who's hot in week 3"))

    def test_word_edges(self):
        # "design" contains "sign" but shouldn't count as a signing
        self.assertIsNone(categorize("New court design unveiled"))

    def test_old_articles_dropped(self):
        roundup = build_news_roundup(parse_feed(SAMPLE_RSS, "Test"), max_age_hours=36, now=NOW)
        all_links = [a["link"] for items in roundup.values() for a in items]
        self.assertNotIn("https://example.com/3", all_links)
        self.assertEqual(len(roundup["Trades"]), 1)
        self.assertEqual(len(roundup["Injuries"]), 1)

    def test_duplicates_removed(self):
        articles = parse_feed(SAMPLE_RSS, "A") + parse_feed(SAMPLE_RSS, "B")
        roundup = build_news_roundup(articles, now=NOW)
        self.assertEqual(len(roundup["Trades"]), 1)

    def test_two_way_player_is_not_a_signing(self):
        self.assertIsNone(categorize("Lakers thriving behind two-way Luka Doncic"))

    def test_nba_filter(self):
        def article(title, link):
            return {"title": title, "link": link}
        self.assertTrue(is_nba_article(article("Anything", "https://cbssports.com/nba/news/x")))
        self.assertFalse(is_nba_article(article("NFL trade deadline", "https://cbssports.com/nfl/news/x")))
        self.assertFalse(is_nba_article(article("NBA bonus code", "https://cbssports.com/betting/news/x")))
        self.assertTrue(is_nba_article(article("Jazz star out a month", "https://yahoo.com/articles/x")))
        self.assertFalse(is_nba_article(article("Kirk Cousins plans talk", "https://yahoo.com/articles/x")))

    def test_messy_feed_gets_cleaned(self):
        # Blank line before <?xml ...?> and a bare "&" both break normal parsing
        # (the first title is inside CDATA, where "&" is allowed; the second isn't)
        messy = b"\n\n" + SAMPLE_RSS.replace(b"three-team trade", b"three-team trade & more")
        messy = messy.replace(b"ankle sprain", b"ankle sprain & bruise")
        articles = parse_feed(messy, "Messy")
        self.assertEqual(articles[0]["title"], "Raptors acquire guard in three-team trade & more")
        self.assertEqual(articles[1]["title"], "Mavericks star ruled out with ankle sprain & bruise")

    def test_html_codes_decoded(self):
        feed = SAMPLE_RSS.replace(b"Mavericks star", b"&amp;#39;It&amp;#39;s over&amp;#39;: Mavericks star")
        articles = parse_feed(feed, "Test")
        self.assertTrue(articles[1]["title"].startswith("'It's over': Mavericks star"))

    def test_bad_xml_raises(self):
        with self.assertRaises(Exception):
            parse_feed(b"<not valid xml", "Broken")


class FakeResponse:
    def __init__(self, content):
        self.content = content

    def raise_for_status(self):
        pass


class TestFetchFeed(unittest.TestCase):

    def test_empty_response_retries_with_simple_headers(self):
        # First call returns nothing, second returns a real feed
        responses = [FakeResponse(b""), FakeResponse(SAMPLE_RSS)]
        with patch.object(news.requests, "get", side_effect=responses) as fake_get:
            articles = news.fetch_feed("https://example.com/feed", "Test")
        self.assertEqual(fake_get.call_count, 2)
        self.assertEqual(len(articles), 3)

    def test_always_empty_returns_none(self):
        responses = [FakeResponse(b""), FakeResponse(b"  ")]
        with patch.object(news.requests, "get", side_effect=responses):
            self.assertIsNone(news.fetch_feed("https://example.com/feed", "Test"))


if __name__ == "__main__":
    unittest.main()
