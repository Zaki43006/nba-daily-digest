"""
config.py - Settings you might want to change, all in one place.

Keeping settings separate from the code means you can change them
without digging through the logic (and without breaking it).
"""

# Your favourite teams, by ESPN's team abbreviation
FAVOURITE_TEAMS = ["DAL", "TOR"]

# Words that mean a news story is about your teams (those stories go first)
FAVOURITE_TEAM_KEYWORDS = ["Mavericks", "Mavs", "Raptors"]

# How many players to show in "Top Performances"
TOP_PERFORMANCES_COUNT = 3

# News feeds (RSS). If one stops working, the others still run.
NEWS_FEEDS = {
    "ESPN": "https://www.espn.com/espn/rss/nba/news",
    "CBS Sports": "https://www.cbssports.com/rss/headlines/nba/",
    "Yahoo Sports": "https://sports.yahoo.com/nba/rss.xml",
}

# Only use news from the last this-many hours
NEWS_MAX_AGE_HOURS = 36

# How many news stories to show (one per topic)
NEWS_COUNT = 3

# Which Gemini model writes the summary and headlines. Run
# "python list_models.py" to see the models your key can use.
GEMINI_MODEL = "gemini-3.5-flash-lite"

# How long to wait for Gemini before giving up and using our own text
GEMINI_TIMEOUT_SECONDS = 120
