"""A small client for ESPN's fantasy baseball API.

ESPN doesn't document this API, so the ID numbers below come from the
open-source espn-api package and from checking them against my own league.
"""

import json
import sys

import requests

from config import SEASON, load_credentials

# fantasy.espn.com answers scripts with a bot check and an empty page. This is
# the read-only host that the espn-api package uses, and it returns plain JSON.
BASE_URL = "https://lm-api-reads.fantasy.espn.com/apis/v3/games/flb"

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

HOME_RUNS = "5"  # ESPN's stat ID for the only stat we care about
ACTUAL_STATS = 0  # statSourceId 1 is projections

BENCH = 16
INJURED_LIST = 17
SLOTS = {
    0: "C", 1: "1B", 2: "2B", 3: "3B", 4: "SS", 5: "OF",
    6: "2B/3B", 7: "1B/3B", 8: "LF", 9: "CF", 10: "RF",
    11: "DH", 12: "UTIL", 13: "P", 14: "SP", 15: "RP",
    16: "BE (bench)", 17: "IL", 19: "IF", 20: "IF/OF",
}

MLB_TEAMS = {
    0: "FA", 1: "Bal", 2: "Bos", 3: "LAA", 4: "ChW", 5: "Cle", 6: "Det",
    7: "KC", 8: "Mil", 9: "Min", 10: "NYY", 11: "Oak", 12: "Sea", 13: "Tex",
    14: "Tor", 15: "Atl", 16: "ChC", 17: "Cin", 18: "Hou", 19: "LAD",
    20: "Wsh", 21: "NYM", 22: "Phi", 23: "Pit", 24: "StL", 25: "SD",
    26: "SF", 27: "Col", 28: "Mia", 29: "Ari", 30: "TB",
}

# Drops show up under three different IDs, depending on how they happened.
MOVE_TYPES = {
    178: "FA_ADDED",
    179: "DROPPED",
    180: "WAIVER_ADDED",
    181: "DROPPED",
    239: "DROPPED",
    244: "TRADED",
}


class League:
    def __init__(self):
        creds = load_credentials()
        self.url = f"{BASE_URL}/seasons/{SEASON}/segments/0/leagues/{creds['league_id']}"
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.session.cookies.set("espn_s2", creds["espn_s2"], domain=".espn.com")
        self.session.cookies.set("SWID", creds["swid"], domain=".espn.com")

    def teams(self):
        return self._get(view="mTeam")["teams"]

    def rosters(self, period):
        """Every team's lineup for one day, including each player's stats."""
        return self._get(view="mRoster", scoringPeriodId=period)["teams"]

    def moves(self, limit=200):
        """Adds, drops and trades from the league's activity feed."""
        # The feed ignores ordinary query parameters and wants its filter as
        # JSON in a header instead.
        feed_filter = {
            "topics": {
                "filterType": {"value": ["ACTIVITY_TRANSACTIONS"]},
                "limit": limit,
                "limitPerMessageSet": {"value": limit},
                "offset": 0,
                "sortMessageDate": {"sortPriority": 1, "sortAsc": False},
                "sortFor": {"sortPriority": 2, "sortAsc": False},
                "filterIncludeMessageTypeIds": {"value": list(MOVE_TYPES)},
            }
        }
        feed = self._get(
            "/communication/",
            headers={"x-fantasy-filter": json.dumps(feed_filter)},
            view="kona_league_communication",
        )
        for topic in feed.get("topics", []):
            for message in topic.get("messages", []):
                if message.get("messageTypeId") in MOVE_TYPES:
                    yield topic["id"], message

    def _get(self, path="", headers=None, **params):
        response = self.session.get(
            self.url + path, params=params, headers=headers, timeout=20
        )
        if response.status_code in (401, 403):
            sys.exit("ESPN rejected the login. The cookies have probably expired.")
        response.raise_for_status()
        return response.json()
