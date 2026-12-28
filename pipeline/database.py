"""The SQLite database where the season builds up, one day at a time."""

import sqlite3

from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS teams (
    team_id     INTEGER PRIMARY KEY,
    team_name   TEXT NOT NULL,
    team_abbrev TEXT,
    moves_used  INTEGER
);

CREATE TABLE IF NOT EXISTS players (
    player_id INTEGER PRIMARY KEY,
    name      TEXT NOT NULL,
    last_name TEXT,
    mlb_team  TEXT
);

CREATE TABLE IF NOT EXISTS daily_roster_stats (
    date               TEXT NOT NULL,
    scoring_period_id  INTEGER NOT NULL,
    team_id            INTEGER NOT NULL REFERENCES teams(team_id),
    player_id          INTEGER NOT NULL REFERENCES players(player_id),
    lineup_slot        TEXT NOT NULL,
    is_active          INTEGER NOT NULL,
    home_runs_that_day REAL NOT NULL,
    PRIMARY KEY (date, team_id, player_id)
);

CREATE TABLE IF NOT EXISTS transactions (
    message_id       TEXT PRIMARY KEY,
    topic_id         TEXT NOT NULL,
    date             TEXT NOT NULL,
    team_id          INTEGER REFERENCES teams(team_id),
    player_id        INTEGER,
    transaction_type TEXT NOT NULL
);
"""


def connect(path=DB_PATH):
    if path != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def upsert(conn, table, keys, row):
    """Insert a row, or update it if we already have one with the same keys.

    This is what makes the pull safe to run twice. ESPN sometimes corrects a
    box score a day or two later, and the new number replaces the old one.
    """
    columns = ", ".join(row)
    values = ", ".join(f":{column}" for column in row)
    updates = ", ".join(f"{c} = excluded.{c}" for c in row if c not in keys)
    conn.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({values}) "
        f"ON CONFLICT ({', '.join(keys)}) DO UPDATE SET {updates}",
        row,
    )
