"""Pull rosters, home runs and roster moves from ESPN into the database.

    python pipeline/pull.py              the last four days
    python pipeline/pull.py --backfill   the whole season so far
    python pipeline/pull.py --start 2026-08-24 --end 2026-08-26
"""

import argparse
from datetime import date, datetime, timedelta, timezone

import espn
from config import LAST_DAY, OPENING_DAY, period_for
from database import connect, upsert

# Four days instead of one, to pick up ESPN's late scoring corrections.
DAYS_TO_REFRESH = 4


def home_runs_on(player, period):
    # Doubleheaders come back as two stat lines for the same day, so add them up.
    return sum(
        line.get("stats", {}).get(espn.HOME_RUNS, 0.0)
        for line in player.get("stats", [])
        if line.get("scoringPeriodId") == period
        and line.get("statSourceId") == espn.ACTUAL_STATS
    )


def save_teams(conn, league):
    for team in league.teams():
        upsert(conn, "teams", ["team_id"], {
            "team_id": team["id"],
            "team_name": team["name"],
            "team_abbrev": team.get("abbrev"),
            "moves_used": team.get("transactionCounter", {}).get("acquisitions"),
        })


def save_day(conn, league, day):
    period = period_for(day)
    for team in league.rosters(period):
        for entry in team.get("roster", {}).get("entries", []):
            player = entry["playerPoolEntry"]["player"]
            slot = entry["lineupSlotId"]

            upsert(conn, "players", ["player_id"], {
                "player_id": player["id"],
                "name": player["fullName"],
                "last_name": player.get("lastName"),
                "mlb_team": espn.MLB_TEAMS.get(player.get("proTeamId")),
            })
            upsert(conn, "daily_roster_stats", ["date", "team_id", "player_id"], {
                "date": day.isoformat(),
                "scoring_period_id": period,
                "team_id": team["id"],
                "player_id": player["id"],
                "lineup_slot": espn.SLOTS.get(slot, f"unknown slot {slot}"),
                # We don't have bench spots, but ESPN still benches a player
                # who has no open position. Those homers don't count.
                "is_active": int(slot not in (espn.BENCH, espn.INJURED_LIST)),
                "home_runs_that_day": home_runs_on(player, period),
            })


def save_moves(conn, league):
    for topic_id, message in league.moves():
        moved_at = datetime.fromtimestamp(message["date"] / 1000, tz=timezone.utc)
        upsert(conn, "transactions", ["message_id"], {
            "message_id": message["id"],
            "topic_id": topic_id,
            "date": moved_at.date().isoformat(),
            "team_id": message.get("to"),
            "player_id": message.get("targetId"),
            "transaction_type": espn.MOVE_TYPES[message["messageTypeId"]],
        })


def parse_args():
    parser = argparse.ArgumentParser(description="Pull Dingers Only data from ESPN.")
    parser.add_argument("--backfill", action="store_true", help="start from Opening Day")
    parser.add_argument("--start", type=date.fromisoformat, help="first day, YYYY-MM-DD")
    parser.add_argument("--end", type=date.fromisoformat, help="last day, YYYY-MM-DD")
    args = parser.parse_args()
    if bool(args.start) != bool(args.end):
        parser.error("--start and --end go together")
    return args


def days_to_pull(args, today):
    end = args.end or today - timedelta(days=1)
    if args.backfill:
        start = OPENING_DAY
    else:
        start = args.start or end - timedelta(days=DAYS_TO_REFRESH - 1)

    start, end = max(start, OPENING_DAY), min(end, LAST_DAY)
    return [start + timedelta(days=n) for n in range((end - start).days + 1)]


def main():
    days = days_to_pull(parse_args(), date.today())
    if not days:
        print("No games in that window, so there's nothing to pull.")
        return

    league = espn.League()
    conn = connect()
    save_teams(conn, league)
    for day in days:
        print(f"Pulling {day}")
        save_day(conn, league, day)
        conn.commit()
    save_moves(conn, league)
    conn.commit()
    conn.close()


if __name__ == "__main__":
    main()
