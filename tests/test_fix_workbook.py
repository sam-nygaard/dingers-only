import xml.etree.ElementTree as ET

import pytest
from PIL import Image

import fix_workbook

# Judge has the wrong photo, and O'Hearn's isn't in the file at all.
WORKBOOK = """<workbook>
  <encoding attr='shape' palette='player_headshots' type='shape'>
            <map to='player_headshots/Pete Alonso.png'>
              <bucket>&quot;Aaron Judge&quot;</bucket>
            </map>
          </encoding>
  <external>
    <shapes>
      <shape name='player_headshots/Aaron Judge.png'>
        AAAA
      </shape>
    </shapes>
  </external>
</workbook>
"""


@pytest.fixture
def photos(tmp_path):
    Image.new("RGB", (600, 436)).save(tmp_path / "Ryan O'Hearn.png")
    return tmp_path


def test_every_player_gets_their_own_photo(photos):
    fixed, added = fix_workbook.fix(WORKBOOK, ["Aaron Judge", "Ryan O'Hearn"], photos)

    root = ET.fromstring(fixed)
    links = {m.findtext("bucket"): m.get("to") for m in root.iter("map")}
    assert links == {
        '"Aaron Judge"': "player_headshots/Aaron Judge.png",
        '"Ryan O\'Hearn"': "player_headshots/Ryan O'Hearn.png",
    }
    assert {s.get("name") for s in root.iter("shape")} == set(links.values())
    assert added == ["Ryan O'Hearn"]


def test_running_it_again_changes_nothing(photos):
    players = ["Aaron Judge", "Ryan O'Hearn"]
    once, _ = fix_workbook.fix(WORKBOOK, players, photos)
    twice, added = fix_workbook.fix(once, players, photos)
    assert (twice, added) == (once, [])
