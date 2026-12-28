"""Season settings, file locations and my ESPN login."""

import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "dingers_only.db"
HEADSHOTS_DIR = (
    Path.home() / "Documents" / "My Tableau Repository" / "Shapes" / "player_headshots"
)

# These change every year. ESPN numbers each day of the season as a "scoring
# period". In 2026 Opening Day was period 2, because period 1 is a preseason
# placeholder. All of these come from the league's mStatus view.
SEASON = 2026
OPENING_DAY = date(2026, 3, 26)
FIRST_PERIOD = 2
FINAL_PERIOD = 187

# House rule: five roster moves per team for the whole year.
MOVE_LIMIT = 5


def period_for(day):
    return FIRST_PERIOD + (day - OPENING_DAY).days


LAST_DAY = OPENING_DAY + timedelta(days=FINAL_PERIOD - FIRST_PERIOD)


def load_credentials():
    """Read the league ID and ESPN cookies from a file outside the repo."""
    default = Path.home() / ".dingers_only" / "credentials.json"
    path = Path(os.environ.get("DINGERS_ONLY_CREDENTIALS", default)).expanduser()
    if not path.exists():
        sys.exit(f"No credentials file at {path}. The README explains how to make one.")

    creds = json.loads(path.read_text())
    missing = [key for key in ("league_id", "espn_s2", "swid") if not creds.get(key)]
    if missing:
        sys.exit(f"{path} is missing: {', '.join(missing)}")
    return creds
