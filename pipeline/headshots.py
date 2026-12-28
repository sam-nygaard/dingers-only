"""Download a photo for every player into Tableau's Shapes folder.

Photos we already have are skipped, so most days this downloads nothing.
"""

import csv
import re
import time

import requests

from config import DATA_DIR, HEADSHOTS_DIR
from espn import USER_AGENT


def photo_filename(player_name):
    """The player's name as a filename, minus characters that aren't allowed."""
    return re.sub(r'[\\/:*?"<>|]', "", player_name).strip() + ".png"


def main():
    HEADSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(DATA_DIR / "players.csv", newline="", encoding="utf-8") as f:
        players = list(csv.DictReader(f))

    for player in players:
        path = HEADSHOTS_DIR / photo_filename(player["name"])
        if path.exists():
            continue
        try:
            response = requests.get(
                player["headshot_url"], headers={"User-Agent": USER_AGENT}, timeout=20
            )
            response.raise_for_status()
        except requests.RequestException as error:
            # One missing photo shouldn't stop the rest.
            print(f"Couldn't get {player['name']}: {error}")
            continue
        path.write_bytes(response.content)
        print(f"Added {player['name']}")
        time.sleep(0.3)


if __name__ == "__main__":
    main()
