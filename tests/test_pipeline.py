"""Tests for the ways this league's numbers have gone wrong, or could."""

from argparse import Namespace
from datetime import date

import espn
import export
import pull
from config import LAST_DAY, period_for
from database import connect

DAY = date(2026, 4, 30)


def stat_line(homers, period, source=espn.ACTUAL_STATS):
    return {
        "scoringPeriodId": period,
        "statSourceId": source,
        "stats": {espn.HOME_RUNS: homers},
    }


def lineup_entry(slot, homers, day=DAY):
    return {
        "lineupSlotId": slot,
        "playerPoolEntry": {
            "player": {
                "id": 100 + slot,
                "fullName": f"Player {slot}",
                "lastName": str(slot),
                "proTeamId": 22,
                "stats": [stat_line(homers, period_for(day))],
            }
        },
    }


class FakeLeague:
    def __init__(self, *entries):
        self.entries = list(entries)

    def teams(self):
        return [{"id": 1, "name": "Long Balls", "abbrev": "LONG",
                 "transactionCounter": {"acquisitions": 2}}]

    def rosters(self, period):
        return [{"id": 1, "roster": {"entries": self.entries}}]


def saved_day(*entries):
    conn = connect(":memory:")
    league = FakeLeague(*entries)
    pull.save_teams(conn, league)
    pull.save_day(conn, league, DAY)
    return conn


def test_both_games_of_a_doubleheader_count():
    period = period_for(DAY)
    player = {"stats": [stat_line(1.0, period), stat_line(1.0, period)]}
    assert pull.home_runs_on(player, period) == 2


def test_projections_and_other_days_do_not_count():
    period = period_for(DAY)
    player = {"stats": [stat_line(1.0, period, source=1), stat_line(3.0, period - 1)]}
    assert pull.home_runs_on(player, period) == 0


def test_bench_and_injured_list_homers_do_not_count():
    conn = saved_day(
        lineup_entry(1, 2.0), lineup_entry(espn.BENCH, 1.0), lineup_entry(espn.INJURED_LIST, 1.0)
    )
    last_row = list(export.team_daily_hr(conn))[-1]
    assert last_row[-2:] == (2.0, 2.0)


def test_a_fully_benched_team_still_gets_a_row():
    conn = saved_day(lineup_entry(espn.BENCH, 1.0))
    last_row = list(export.team_daily_hr(conn))[-1]
    assert last_row[0] == DAY.isoformat()
    assert last_row[-2:] == (0.0, 0.0)


def test_pulling_a_day_twice_changes_nothing():
    conn = saved_day(lineup_entry(1, 2.0))
    before = list(export.team_daily_hr(conn))
    pull.save_day(conn, FakeLeague(lineup_entry(1, 2.0)), DAY)
    assert list(export.team_daily_hr(conn)) == before


def test_nothing_is_pulled_in_the_offseason():
    args = Namespace(start=None, end=None, backfill=False)
    assert pull.days_to_pull(args, today=date(2026, 12, 25)) == []


def test_a_backfill_stops_on_the_last_day():
    args = Namespace(start=None, end=None, backfill=True)
    days = pull.days_to_pull(args, today=date(2026, 12, 25))
    assert (len(days), days[-1]) == (186, LAST_DAY)
