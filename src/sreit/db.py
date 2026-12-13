"""SQLite schema and small helpers. Writes are upserts, so a failed source never deletes good data."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS reits (
    ticker        TEXT PRIMARY KEY,
    yahoo_symbol  TEXT NOT NULL,
    name          TEXT NOT NULL,
    sector        TEXT NOT NULL,
    fy_end_month  INTEGER,
    notes         TEXT
);

-- Raw daily closes from Yahoo Finance (split-adjusted, not dividend-adjusted).
CREATE TABLE IF NOT EXISTS prices_daily (
    ticker     TEXT NOT NULL REFERENCES reits(ticker),
    date       TEXT NOT NULL,
    close      REAL NOT NULL,
    volume     INTEGER,
    ingested_at TEXT NOT NULL,
    PRIMARY KEY (ticker, date)
);

-- One row per distribution, keyed by ex-date.
CREATE TABLE IF NOT EXISTS distributions (
    ticker   TEXT NOT NULL REFERENCES reits(ticker),
    ex_date  TEXT NOT NULL,
    amount   REAL NOT NULL,
    ingested_at TEXT NOT NULL,
    PRIMARY KEY (ticker, ex_date)
);

-- 10-year SGS yield in percent. source says where each value came from.
CREATE TABLE IF NOT EXISTS sgs_yield_daily (
    date       TEXT PRIMARY KEY,
    yield_pct  REAL NOT NULL,
    source     TEXT NOT NULL,
    ingested_at TEXT NOT NULL
);

-- NAV per unit as reported in results, loaded from data/reference/nav_per_unit.csv.
CREATE TABLE IF NOT EXISTS nav_reports (
    ticker          TEXT NOT NULL REFERENCES reits(ticker),
    period_end      TEXT NOT NULL,
    nav_reported    REAL NOT NULL,   -- as printed in the report
    nav_per_unit    REAL NOT NULL,   -- restated to today's unit basis (after consolidations)
    announced_date  TEXT,
    available_from  TEXT NOT NULL,   -- first day the market could know this NAV
    source_url      TEXT,
    notes           TEXT,
    PRIMARY KEY (ticker, period_end)
);

-- Derived, one row per REIT per trading day. Rebuilt from the tables above each run.
CREATE TABLE IF NOT EXISTS metrics_daily (
    ticker          TEXT NOT NULL REFERENCES reits(ticker),
    date            TEXT NOT NULL,
    close           REAL NOT NULL,
    ttm_distribution REAL,
    ttm_yield_pct   REAL,
    sgs10y_pct      REAL,
    spread_bps      REAL,
    nav_per_unit    REAL,
    nav_period_end  TEXT,
    nav_age_days    INTEGER,
    p_nav           REAL,
    PRIMARY KEY (ticker, date)
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id       TEXT PRIMARY KEY,
    started_at   TEXT NOT NULL,
    finished_at  TEXT,
    status       TEXT,          -- ok | partial | failed
    summary      TEXT
);

CREATE TABLE IF NOT EXISTS source_status (
    run_id    TEXT NOT NULL,
    source    TEXT NOT NULL,
    ok        INTEGER NOT NULL,
    rows      INTEGER,
    message   TEXT,
    PRIMARY KEY (run_id, source)
);

CREATE TABLE IF NOT EXISTS dq_issues (
    run_id    TEXT NOT NULL,
    check_name TEXT NOT NULL,
    ticker    TEXT,
    date      TEXT,
    severity  TEXT NOT NULL,    -- info | warning | error
    message   TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_metrics_date ON metrics_daily(date);
CREATE INDEX IF NOT EXISTS ix_dq_run ON dq_issues(run_id);
"""


def connect(path: Path | str = DB_PATH) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def _py(value):
    """sqlite3 stores numpy integers as raw bytes, so convert numpy scalars and missing values first."""
    if pd.isna(value):
        return None
    return value.item() if hasattr(value, "item") else value


def upsert(conn: sqlite3.Connection, table: str, df: pd.DataFrame) -> int:
    """Insert or replace rows; never deletes rows that are not in df."""
    if df.empty:
        return 0
    cols = list(df.columns)
    sql = f"INSERT OR REPLACE INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
    rows = [tuple(_py(v) for v in r) for r in df.itertuples(index=False, name=None)]
    conn.executemany(sql, rows)
    conn.commit()
    return len(rows)


def replace_table(conn: sqlite3.Connection, table: str, df: pd.DataFrame) -> int:
    """For derived tables only: clear and rewrite in one transaction."""
    with conn:
        conn.execute(f"DELETE FROM {table}")
    return upsert(conn, table, df)


def read(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> pd.DataFrame:
    return pd.read_sql_query(sql, conn, params=params)
