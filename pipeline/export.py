"""Write the CSV files that Tableau reads.

Every file is rebuilt from the database each time. It only takes a moment, and
it means the dashboard can't drift away from the data behind it.
"""

import csv
from datetime import date, timedelta

from config import DATA_DIR, MOVE_LIMIT, OPENING_DAY
from database import connect

HEADSHOT_URL = "https://a.espncdn.com/i/headshots/mlb/players/full/{}.png"

# Every line on the season chart starts from zero the day before Opening Day.
# Without this row, teams that homered on Opening Day start partway up.
DAY_ZERO = (OPENING_DAY - timedelta(days=1)).isoformat()


def day_of_season(day):
    return (date.fromisoformat(day) - OPENING_DAY).days + 1


def moves_left(used):
    return None if used is None else MOVE_LIMIT - used


def team_daily_hr(conn):
    yield ("date", "day_of_season", "team_id", "team_name", "team_abbrev",
           "moves_used", "moves_remaining", "home_runs_that_day", "cumulative_hr")

    def row(day, team, homers, total):
        return (day, day_of_season(day), team["team_id"], team["team_name"],
                team["team_abbrev"], team["moves_used"],
                moves_left(team["moves_used"]), homers, total)

    for team in conn.execute("SELECT * FROM teams ORDER BY team_id"):
        yield row(DAY_ZERO, team, 0, 0)

    # Benched players are zeroed out here instead of filtered out. If a manager
    # benches the whole team, the team still needs a row for that day, or it
    # disappears from the standings.
    days = conn.execute("""
        SELECT date, teams.*,
               SUM(CASE WHEN is_active THEN home_runs_that_day ELSE 0.0 END) AS homers
        FROM daily_roster_stats
        JOIN teams USING (team_id)
        GROUP BY team_id, date
        ORDER BY team_id, date
    """)
    totals = {}
    for day in days:
        team_id = day["team_id"]
        totals[team_id] = totals.get(team_id, 0) + day["homers"]
        yield row(day["date"], day, day["homers"], totals[team_id])


def player_daily_hr(conn):
    yield ("date", "day_of_season", "team_id", "team_name", "team_abbrev",
           "player_id", "player_name", "last_name", "lineup_slot", "is_active",
           "home_runs_that_day", "cumulative_hr")

    days = conn.execute("""
        SELECT *
        FROM daily_roster_stats
        JOIN teams USING (team_id)
        JOIN players USING (player_id)
        ORDER BY player_id, date
    """).fetchall()

    def row(day, player, slot, active, homers, total):
        return (day, day_of_season(day), player["team_id"], player["team_name"],
                player["team_abbrev"], player["player_id"], player["name"],
                player["last_name"], slot, active, homers, total)

    # Only drafted players get a day zero. Someone picked up in July shouldn't
    # have a flat line running back to March.
    for day in days:
        if day["date"] == OPENING_DAY.isoformat():
            yield row(DAY_ZERO, day, "", "", 0, 0)

    # This total includes homers hit on the bench or the IL. Filter to
    # is_active = 1 to match what the team was credited with.
    totals = {}
    for day in days:
        player_id = day["player_id"]
        totals[player_id] = totals.get(player_id, 0) + day["home_runs_that_day"]
        yield row(day["date"], day, day["lineup_slot"], day["is_active"],
                  day["home_runs_that_day"], totals[player_id])


def teams(conn):
    yield "team_id", "team_name", "team_abbrev", "moves_used", "moves_remaining"
    for team in conn.execute("SELECT * FROM teams ORDER BY team_id"):
        yield (team["team_id"], team["team_name"], team["team_abbrev"],
               team["moves_used"], moves_left(team["moves_used"]))


def players(conn):
    yield ("player_id", "name", "last_name", "mlb_team", "headshot_url",
           "first_rostered_date", "last_rostered_date")
    rows = conn.execute("""
        SELECT players.*, MIN(date) AS first_day, MAX(date) AS last_day
        FROM players
        JOIN daily_roster_stats USING (player_id)
        GROUP BY player_id
        ORDER BY name
    """)
    for player in rows:
        yield (player["player_id"], player["name"], player["last_name"],
               player["mlb_team"], HEADSHOT_URL.format(player["player_id"]),
               player["first_day"], player["last_day"])


def transactions(conn):
    yield ("date", "team_id", "team_name", "team_abbrev", "player_id",
           "player_name", "transaction_type")
    # Left joins, because a dropped player may never have made it into a daily
    # lineup and wouldn't be in the players table.
    yield from conn.execute("""
        SELECT date, t.team_id, team_name, team_abbrev, t.player_id, name,
               transaction_type
        FROM transactions AS t
        LEFT JOIN teams USING (team_id)
        LEFT JOIN players USING (player_id)
        ORDER BY date, t.team_id
    """)


def export_all(conn, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for table in (team_daily_hr, player_daily_hr, teams, players, transactions):
        with open(folder / f"{table.__name__}.csv", "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(table(conn))


if __name__ == "__main__":
    export_all(connect(), DATA_DIR)
    print(f"Wrote the CSVs to {DATA_DIR}")
