"""
news.py - Builds a short NBA news roundup from RSS feeds.

What's RSS?
    A news site's RSS feed is an XML file listing its latest articles:
    title, link, and publish date. It's meant to be read by programs,
    so it's much more reliable than scraping the website itself.

We read each feed with Python's built-in XML parser (no extra package),
keep only recent articles, remove duplicates, and sort them into
Trades / Injuries / Signings & Moves using keyword matching.
"""

import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests

from espn_api import HEADERS, TIMEOUT_SECONDS

# Same as the ESPN headers, but asking for a feed (XML) instead of JSON
RSS_HEADERS = {**HEADERS, "Accept": "application/rss+xml, application/xml, text/xml, */*"}

# Plain headers to retry with if a site sends back an empty response
SIMPLE_HEADERS = {"User-Agent": "Mozilla/5.0"}

# Some feeds mix in other sports. If the link's address has one of these,
# it's not an NBA story.
OTHER_SPORT_PATHS = [
    "/nfl/", "/mlb/", "/nhl/", "/college-football/", "/college-basketball/",
    "/soccer/", "/golf/", "/wnba/", "/betting/", "/fantasy/",
]

# If the link doesn't say "/nba/", we keep the story only if the title
# mentions the NBA or a team nickname.
NBA_WORDS = re.compile(
    r"\b(NBA|Hawks|Celtics|Nets|Hornets|Bulls|Cavaliers|Cavs|Mavericks|Mavs|"
    r"Nuggets|Pistons|Warriors|Rockets|Pacers|Clippers|Lakers|Grizzlies|Heat|"
    r"Bucks|Timberwolves|Wolves|Pelicans|Knicks|Thunder|Magic|76ers|Sixers|Suns|"
    r"Blazers|Kings|Spurs|Raptors|Jazz|Wizards)\b",
    re.IGNORECASE,
)

# Keyword patterns for each category.
# \b means "word edge", so \bsign\b matches "sign" but not "design".
# (s|ed|ing)? means the ending is optional: sign, signs, signed, signing.
CATEGORIES = {
    "Trades": [
        r"\btrad(e|es|ed|ing)\b",
        r"\bacquir(e|es|ed|ing)\b",
        r"\bswap\b",
    ],
    "Injuries": [
        r"\binjur(y|ies|ed)\b",
        r"\bruled out\b",
        r"\bsprain(ed)?\b",
        r"\bstrain(ed)?\b",
        r"\bsurgery\b",
        r"\bfracture(d)?\b",
        r"\btorn\b",
        r"\bconcussion\b",
        r"\bsidelined\b",
        r"\bday-to-day\b",
        r"\bout (indefinitely|for)\b",
        r"\bMRI\b",
    ],
    "Signings & Moves": [
        r"\bsign(s|ed|ing)?\b",
        r"\bextension\b",
        r"\bcontract\b",
        r"\bwaive(s|d)?\b",
        r"\brelease(s|d)?\b",
        r"\bagree(s|d)? to\b",
    ],
}

# Compile once (turn the text patterns into ready-to-use regex objects)
COMPILED = {
    category: [re.compile(pattern, re.IGNORECASE) for pattern in patterns]
    for category, patterns in CATEGORIES.items()
}


def _parse_date(text: str | None) -> datetime | None:
    """Turn an RSS date like 'Tue, 10 Nov 2026 05:33:03 EST' into a datetime."""
    if not text:
        return None
    try:
        parsed = parsedate_to_datetime(text.strip())        # RSS style
    except (TypeError, ValueError):
        try:
            parsed = datetime.fromisoformat(text.strip())    # Atom style
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _clean_xml(xml_bytes: bytes) -> str:
    """Fix the two most common problems that make real feeds fail to parse.

    1. Text before the <?xml ...?> line (even a blank line breaks it).
       We remove the <?xml ...?> line completely; it's optional.
    2. A bare "&" that isn't part of something like "&amp;".
    """
    text = xml_bytes.decode("utf-8", errors="replace")
    text = re.sub(r"^\s*(\ufeff)?\s*<\?xml[^>]*\?>", "", text).lstrip()
    # Characters that aren't allowed anywhere in XML
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    # "&" not followed by a name and ";" becomes "&amp;".
    # Text inside <![CDATA[ ... ]]> is allowed to have "&", so we skip those parts.
    parts = re.split(r"(<!\[CDATA\[.*?\]\]>)", text, flags=re.DOTALL)
    for i, part in enumerate(parts):
        if not part.startswith("<![CDATA["):
            parts[i] = re.sub(r"&(?!#?\w+;)", "&amp;", part)
    return "".join(parts)


def _clean_title(title: str | None) -> str:
    """Strip spaces and decode leftover HTML codes like &#39; (an apostrophe)."""
    return html.unescape((title or "").strip())


def parse_feed(xml_bytes: bytes, source: str) -> list[dict]:
    """Pull the articles out of one feed's XML.

    Handles RSS (<item>) and Atom (<entry>), the two common feed formats.
    If the XML is slightly broken, it cleans it up and tries once more.
    """
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        root = ET.fromstring(_clean_xml(xml_bytes))  # if this fails too, give up
    articles = []

    # RSS: <rss><channel><item><title>...</title><link>...</link>
    for item in root.iter("item"):
        articles.append({
            "title": _clean_title(item.findtext("title")),
            "link": (item.findtext("link") or "").strip(),
            "published": _parse_date(item.findtext("pubDate")),
            "source": source,
        })

    # Atom: <feed><entry><title>...</title><link href="..."/>
    atom = "{http://www.w3.org/2005/Atom}"
    for entry in root.iter(f"{atom}entry"):
        link = entry.find(f"{atom}link")
        articles.append({
            "title": _clean_title(entry.findtext(f"{atom}title")),
            "link": link.get("href", "") if link is not None else "",
            "published": _parse_date(
                entry.findtext(f"{atom}published") or entry.findtext(f"{atom}updated")
            ),
            "source": source,
        })

    # Drop anything without a title or link
    return [a for a in articles if a["title"] and a["link"]]


def _download(url: str, headers: dict) -> bytes:
    """Download a URL and return the raw bytes (errors are raised)."""
    response = requests.get(url, headers=headers, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.content


def fetch_feed(url: str, source: str) -> list[dict] | None:
    """Download and read one feed. Returns None if it failed."""
    try:
        content = _download(url, RSS_HEADERS)
        if not content.strip():
            # Some sites send an empty page if they don't like the headers.
            # Try once more with the simplest possible headers.
            content = _download(url, SIMPLE_HEADERS)
    except requests.exceptions.RequestException as error:
        print(f"Warning: couldn't download the {source} feed: {error}")
        return None

    if not content.strip():
        print(f"Warning: the {source} feed came back empty, skipping it.")
        return None

    try:
        return parse_feed(content, source)
    except ET.ParseError as error:
        # Show what we actually got, to make fixing it easier
        start = content[:80].decode("utf-8", errors="replace").replace("\n", " ")
        print(f"Warning: the {source} feed isn't valid XML ({error}). It starts with: {start!r}")
        return None


def is_nba_article(article: dict) -> bool:
    """Decide if an article is about the NBA."""
    link = article["link"].lower()
    if any(path in link for path in OTHER_SPORT_PATHS):
        return False
    if "/nba/" in link:
        return True
    return bool(NBA_WORDS.search(article["title"]))


def categorize(title: str) -> str | None:
    """Return the first category whose keywords appear in the title, or None."""
    for category, patterns in COMPILED.items():
        if any(pattern.search(title) for pattern in patterns):
            return category
    return None


def _dedupe_key(title: str) -> str:
    """Lowercase and strip punctuation, so the same story from two feeds matches."""
    return re.sub(r"[^a-z0-9 ]", "", title.lower()).strip()


def build_news_roundup(
    articles: list[dict],
    max_age_hours: int = 36,
    per_category: int = 4,
    other_count: int = 3,
    now: datetime | None = None,
) -> dict:
    """Sort articles into categories.

    Returns {"Trades": [...], "Injuries": [...], "Signings & Moves": [...],
             "Other headlines": [...]}
    """
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=max_age_hours)

    # Newest first; articles with no date go last
    oldest = datetime.min.replace(tzinfo=timezone.utc)
    articles = sorted(articles, key=lambda a: a["published"] or oldest, reverse=True)

    roundup = {category: [] for category in CATEGORIES}
    roundup["Other headlines"] = []
    seen = set()

    for article in articles:
        if article["published"] and article["published"] < cutoff:
            continue  # too old
        if not is_nba_article(article):
            continue  # another sport, or an ad
        key = _dedupe_key(article["title"])
        if key in seen:
            continue  # same story already added from another feed
        seen.add(key)

        category = categorize(article["title"])
        if category and len(roundup[category]) < per_category:
            roundup[category].append(article)
        elif category is None and len(roundup["Other headlines"]) < other_count:
            roundup["Other headlines"].append(article)

    return roundup


def fetch_news(feeds: dict[str, str], **options) -> tuple[dict, list[str]]:
    """Download every feed and build the roundup.

    feeds: {"ESPN": "https://...", "CBS Sports": "https://..."}
    Returns the roundup and a list of feeds that failed.
    """
    all_articles = []
    failed = []
    for source, url in feeds.items():
        articles = fetch_feed(url, source)
        if articles is None:
            failed.append(source)
        else:
            all_articles.extend(articles)
    return build_news_roundup(all_articles, **options), failed


# Capitalized words that show up in lots of headlines but aren't names
COMMON_WORDS = {
    "What", "Why", "How", "When", "Sources", "Source", "Report", "Another",
    "After", "With", "From", "Week", "Update", "Injury", "Trade", "Here",
    "This", "That", "Their", "They", "Could", "Will", "Rankings", "Power",
}


def _names_in(title: str) -> set[str]:
    """Capitalized words that are probably names: "Lauri Markkanen" -> {"Lauri", "Markkanen"}."""
    words = re.findall(r"\b[A-Z][A-Za-z'-]{3,}\b", title)
    return {w for w in words if w not in COMMON_WORDS and w.upper() != w}


def pick_top_stories(roundup: dict, count: int = 3, priority_words: list[str] | None = None) -> list[dict]:
    """Choose a few stories, one per topic.

    Order:
        1. stories about your teams (title has one of priority_words)
        2. then one from each category in turn: Injuries, Trades, Signings, Other

    A story is skipped if it's probably the same topic as one already picked:
    it shares 2+ names with it, or it's in the same category and shares 1 name.
    So 4 articles about the same injury only show up once.
    """
    order = ["Injuries", "Trades", "Signings & Moves", "Other headlines"]
    # Remember each article's category, so we can compare them later
    queues = [[(category, a) for a in roundup.get(category, [])] for category in order]
    priority = re.compile(r"\b(" + "|".join(map(re.escape, priority_words)) + r")\b", re.IGNORECASE) \
        if priority_words else None

    picked = []  # list of (category, article)

    def same_topic(a: tuple, b: tuple) -> bool:
        shared = _names_in(a[1]["title"]) & _names_in(b[1]["title"])
        return len(shared) >= 2 or (a[0] == b[0] and len(shared) >= 1)

    def try_add(item: tuple) -> bool:
        if item in picked or any(same_topic(item, chosen) for chosen in picked):
            return False
        picked.append(item)
        return True

    # 1. Your teams first
    if priority:
        for queue in queues:
            for item in queue:
                if len(picked) < count and priority.search(item[1]["title"]):
                    try_add(item)

    # 2. Then take turns between categories
    while len(picked) < count and any(queues):
        for queue in queues:
            while queue and len(picked) < count:
                if try_add(queue.pop(0)):
                    break  # one per category per round
    return [article for _, article in picked]
