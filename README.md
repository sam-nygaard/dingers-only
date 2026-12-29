# Dingers Only

**A daily dashboard for my home-run-only fantasy baseball league, 2026 season**

**[See the dashboard on Tableau Public](https://public.tableau.com/app/profile/samson.nygaard4645/viz/DingersOnlyAHome-Run-OnlyFantasyBaseballLeague/DingersOnlyDailyDash)**

I'm the commissioner of a fantasy baseball league called Dingers Only, where the only stat that counts is home runs. The team with the most at the end of the season wins.

It's meant to be a casual league. Each team gets five roster moves for the whole year, mostly to cover injuries, so nobody has to watch free agency or churn their roster every morning. You draft your guys and root for dingers.

I built a daily Tableau dashboard so everyone in the league could keep up with the 2026 season. It shows:

- The current standings and how far back each team is
- Who homered the day before
- The hottest teams and players over the last 7 or 14 days
- Each team's home run total over the season

This repo is the Python behind it. It's designed to run every morning during the season, pull the latest lineups and home runs from ESPN, and rebuild the files Tableau reads.

## How it works

```
ESPN  →  SQLite  →  CSV files  →  Tableau
```

| File | What it does |
| --- | --- |
| `pipeline/pull.py` | Pulls each day's lineups, home runs and roster moves from ESPN |
| `pipeline/export.py` | Turns the database into CSVs for Tableau |
| `pipeline/headshots.py` | Downloads player photos for the dashboard |
| `pipeline/fix_workbook.py` | Fixes player photos that Tableau matched to the wrong name |
| `pipeline/espn.py` | Talks to ESPN's API |
| `pipeline/database.py` | Sets up the SQLite tables |
| `pipeline/config.py` | Holds the season dates and house rules |

## Data challenges

**Doubleheaders.** ESPN reports each game of a doubleheader separately, so the pipeline adds them together. I validated the totals against ESPN's own standings mid-season.

**Active lineups.** Only home runs from a team's active lineup count. The league has no bench spots, but ESPN still lists a player as benched when he doesn't fit an open position. The pipeline stores every player's lineup slot for every day, so it can leave out bench and injured list homers while still recording a daily total for every team, even when that total is zero. That keeps the standings complete on any date.

**Player photos.** Tableau can give players the wrong photo when someone new joins a roster. The next section covers why that happens and how I fix it.

## How player photos are matched

Tableau calls these custom shapes. `headshots.py` saves each photo to a Tableau shapes folder under the player's name, such as `Aaron Judge.png`. For a photo to show up correctly, the workbook needs two things:

1. **A link** from the player's name to an image file.
2. **The image itself**, stored inside the workbook as base64 text.

A Tableau workbook (`.twb`) is an XML file, so both are readable. Here's a trimmed example:

```xml
<encoding attr='shape' field='[none:player_name:nk]' palette='player_headshots' type='shape'>
  <map to='player_headshots/Aaron Judge.png'>
    <bucket>&quot;Aaron Judge&quot;</bucket>
  </map>
</encoding>

<shapes>
  <shape name='player_headshots/Aaron Judge.png'>iVBORw0KGgo...</shape>
</shapes>
```

**What breaks.** Tableau's Assign Palette button fills in those links by position: the first player in the list gets the first photo in the folder, and so on. It never compares the names. When a team adds a player mid-season, the two lists can fall out of step, and a player ends up linked to someone else's photo. Tableau doesn't show an error, so the only sign is the wrong face on the dashboard. Correcting the link alone isn't enough either, because a new player's image may not be in the workbook yet.

**The fix.** `fix_workbook.py` skips Assign Palette and edits the XML directly:

1. It reads every player's name from `players.csv`.
2. It rewrites all of the links, building each one from the player's own name, so list order no longer matters.
3. It finds any player whose image is missing from the workbook, resizes their photo to 300 pixels wide, and embeds it.
4. It checks that the XML is still valid, that every player links to their own photo, and that every linked image is in the file. If anything is off, it stops without saving.

The result is saved as a new workbook, so the original is never changed. To run it, save and close the workbook, then:

```
python pipeline/fix_workbook.py "My Dashboard.twb" "My Dashboard (fixed).twb"
```

The workbook needs to have a shape palette named `player_headshots` that has already been assigned once.

## Sample data

`sample_data/` has the full 2026 season, so you can explore it or build your own version without an ESPN login. The players and home runs are real. I changed the team names to keep my league mates out of it.

| File | One row per |
| --- | --- |
| `team_daily_hr.csv` | Team per day, with a running total |
| `player_daily_hr.csv` | Rostered player per day, with lineup slot and a running total |
| `players.csv` | Player |
| `teams.csv` | Team |
| `transactions.csv` | Add or drop |

The player running totals include homers hit on the bench or injured list. Filter to `is_active = 1` and add up `home_runs_that_day` to match the team totals.

## Running it on your own league

You'll need Python 3.10 or newer and an ESPN fantasy baseball league.

1. Install the packages:

   ```
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Log in to your league on fantasy.espn.com. The league ID is in the page's address. The two cookies, `espn_s2` and `SWID`, are in Chrome's developer tools under Application > Cookies.

3. Save all three in `~/.dingers_only/credentials.json`. The cookies work like a password, so keep this file out of the repo.

   ```json
   {
     "league_id": "123456",
     "espn_s2": "your espn_s2 cookie",
     "swid": "{your SWID cookie, with the curly braces}"
   }
   ```

4. The season dates in `pipeline/config.py` are set for 2026. Update them for any other year, then run it:

   ```
   python pipeline/pull.py --backfill
   python pipeline/export.py
   python pipeline/headshots.py
   ```

After the first run, leave off `--backfill` and it only refreshes the last four days. To run it every morning on a Mac, put your own paths in `schedule/dingers-only.plist`, copy it to `~/Library/LaunchAgents`, and load it with `launchctl load`. Once the season is over, the pull finds no games and stops on its own.

Run the tests with `pytest`.

## Credits

Data and player photos come from ESPN. The photos aren't included here. The [espn-api](https://github.com/cwendt94/espn-api) project was a big help in making sense of ESPN's API. This is an unofficial fan project and isn't affiliated with ESPN or MLB.
