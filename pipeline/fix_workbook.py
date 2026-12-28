"""Put the right face on every player in the Tableau workbook.

    python pipeline/fix_workbook.py "My Dashboard.twb" "My Dashboard (fixed).twb"

Tableau's Assign Palette button matches photos to players by their position in
the list, not by name. Whenever someone picked up a new player mid-season, the
list shifted and players started showing up with someone else's face.

A .twb file is just XML, so this script skips the button and edits the file. A
photo needs two things in there: an entry linking the player's name to an image,
and the image itself. This script writes every link and embeds any image that's
missing.

Save and close the workbook first. The original is never changed.
"""

import argparse
import base64
import csv
import html
import io
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

from config import DATA_DIR, HEADSHOTS_DIR
from headshots import photo_filename

PALETTE = "player_headshots"
PHOTO_WIDTH = 300  # the size Tableau uses when it embeds these itself

# I edit the file as text because rewriting it with an XML library would touch
# every line of a 9 MB workbook. These patterns find the two parts I need.
LINKS = re.compile(
    rf"(<encoding attr='shape'[^>]*palette='{PALETTE}'[^>]*>\r?\n)"
    r"(.*?)(\r?\n[ \t]*</encoding>)",
    re.DOTALL,
)
IMAGES = re.compile(
    r"(<external>\s*<shapes>\r?\n)(.*?)(\r?\n[ \t]*</shapes>)", re.DOTALL
)
ONE_IMAGE = re.compile(r"[ \t]*<shape name='([^']*)'>.*?</shape>", re.DOTALL)


def image_name(player):
    return f"{PALETTE}/{photo_filename(player)}"


def encoded_photo(path):
    photo = Image.open(path).convert("RGBA")
    height = round(photo.height * PHOTO_WIDTH / photo.width)
    buffer = io.BytesIO()
    photo.resize((PHOTO_WIDTH, height), Image.LANCZOS).save(buffer, "PNG")
    return base64.b64encode(buffer.getvalue()).decode()


def escape(text):
    # Tableau writes apostrophes as &apos; and Python writes them as &#x27;.
    return html.escape(text).replace("&#x27;", "&apos;")


def link_xml(player):
    return [
        f"            <map to='{escape(image_name(player))}'>",
        f"              <bucket>&quot;{escape(player)}&quot;</bucket>",
        "            </map>",
    ]


def image_xml(name, data):
    return [
        f"      <shape name='{escape(name)}'>",
        *(f"        {data[i:i + 76]}" for i in range(0, len(data), 76)),
        "      </shape>",
    ]


def fix(workbook, players, photo_dir):
    """Return the corrected workbook text and the players whose photo was added."""
    newline = "\r\n" if "\r\n" in workbook else "\n"

    links = newline.join(line for player in players for line in link_xml(player))
    workbook, found = LINKS.subn(lambda m: m[1] + links + m[3], workbook)
    section = IMAGES.search(workbook)
    if not found or not section:
        raise ValueError(f"This workbook doesn't use the {PALETTE} palette yet.")

    images = {html.unescape(m[1]): m[0] for m in ONE_IMAGE.finditer(section[2])}
    added = [player for player in players if image_name(player) not in images]
    for player in added:
        name = image_name(player)
        data = encoded_photo(photo_dir / photo_filename(player))
        images[name] = newline.join(image_xml(name, data))

    body = newline.join(images[name] for name in sorted(images))
    workbook = (
        workbook[:section.start()] + section[1] + body + section[3]
        + workbook[section.end():]
    )
    check(workbook, players)
    return workbook, added


def check(workbook, players):
    """Make sure every player points to their own photo and the photo is there."""
    root = ET.fromstring(workbook.encode("utf-8"))
    embedded = {shape.get("name") for shape in root.iter("shape")}
    expected = {f'"{player}"': image_name(player) for player in players}
    for encoding in root.iter("encoding"):
        if encoding.get("attr") == "shape" and encoding.get("palette") == PALETTE:
            links = {m.findtext("bucket"): m.get("to") for m in encoding.iter("map")}
            if links != expected or not embedded.issuperset(links.values()):
                raise ValueError("Some photos still don't match, so nothing was saved.")


def main():
    parser = argparse.ArgumentParser(description="Fix player photos in a Tableau workbook.")
    parser.add_argument("workbook", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--photos", type=Path, default=HEADSHOTS_DIR)
    args = parser.parse_args()
    if args.output.exists():
        sys.exit(f"{args.output} already exists. Pick a new name.")

    with open(DATA_DIR / "players.csv", newline="", encoding="utf-8") as f:
        players = sorted({row["name"] for row in csv.DictReader(f)})

    # Bytes in, bytes out, so Python leaves the line endings alone.
    original = args.workbook.read_bytes().decode("utf-8")
    fixed, added = fix(original, players, args.photos)
    args.output.write_bytes(fixed.encode("utf-8"))
    print(f"Matched {len(players)} players and added {len(added)} new photos.")


if __name__ == "__main__":
    main()
