"""Load the SQLite database for the app.

On Streamlit Cloud the database lives on the repo's `data` branch, which the
daily GitHub Action overwrites. Locally, a database built by the pipeline in
data/sreit.db is used instead. If the download fails, the last copy that was
downloaded is used, so the app never goes blank because GitHub hiccuped.
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

LOCAL_DB = ROOT / "data" / "sreit.db"
REMOTE_DB = os.environ.get(
    "SREIT_DB_URL", "https://raw.githubusercontent.com/raphdraft1/sreit-dashboard/data/sreit.db")
CACHE_DB = Path(tempfile.gettempdir()) / "sreit_cache.db"

# Fixed sector order and colours (categorical palette, assigned in order, never by rank).
SECTOR_COLOURS = {
    "Industrial": "#257de0",
    "Data centre": "#f47230",
    "Retail": "#00b894",
    "Office": "#f2a600",
    "Diversified": "#ee7fac",
    "Healthcare": "#008a17",
    "Hospitality": "#6a4ce2",
}
SECTOR_SYMBOLS = {"Industrial": "circle", "Data centre": "square", "Retail": "diamond", "Office": "triangle-up",
                  "Diversified": "x", "Healthcare": "cross", "Hospitality": "star"}


@st.cache_resource(ttl=3600, show_spinner="Loading the latest data...")
def db_path() -> tuple[str, str]:
    """Return (path, where it came from)."""
    if LOCAL_DB.exists() and not os.environ.get("SREIT_FORCE_REMOTE"):
        return str(LOCAL_DB), "local file"
    try:
        resp = requests.get(REMOTE_DB, timeout=30)
        resp.raise_for_status()
        CACHE_DB.write_bytes(resp.content)
        return str(CACHE_DB), "data branch"
    except Exception as err:  # noqa: BLE001
        if CACHE_DB.exists():
            st.warning(f"Couldn't refresh the data ({err}); showing the last copy downloaded.")
            return str(CACHE_DB), "cached copy"
        st.error("The data isn't available right now. Please try again later.")
        st.stop()


@st.cache_data(ttl=3600)
def query(sql: str, params: tuple = ()) -> pd.DataFrame:
    path, _ = db_path()
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as conn:
        return pd.read_sql_query(sql, conn, params=params)


def reits() -> pd.DataFrame:
    return query("SELECT ticker, name, sector, notes FROM reits ORDER BY sector, name")


def metrics() -> pd.DataFrame:
    df = query("SELECT m.*, r.name, r.sector FROM metrics_daily m JOIN reits r USING (ticker)")
    df["date"] = pd.to_datetime(df["date"])
    return df


def latest_metrics() -> pd.DataFrame:
    df = metrics()
    return df.sort_values("date").groupby("ticker").tail(1).reset_index(drop=True)


def nav_reports(ticker: str) -> pd.DataFrame:
    return query("SELECT period_end, nav_reported, nav_per_unit, announced_date, source_url, notes "
                 "FROM nav_reports WHERE ticker = ? ORDER BY period_end DESC", (ticker,))


def last_run() -> pd.Series | None:
    df = query("SELECT * FROM pipeline_runs WHERE status != 'running' ORDER BY started_at DESC LIMIT 1")
    return None if df.empty else df.iloc[0]


def sgs_source() -> str:
    df = query("SELECT source FROM sgs_yield_daily ORDER BY date DESC LIMIT 1")
    return "" if df.empty else df.iloc[0, 0]


def freshness_caption() -> None:
    run = last_run()
    if run is None:
        return
    status = {"ok": "all sources OK", "partial": "some sources failed, last good data kept",
              "failed": "refresh failed, showing last good data"}.get(run["status"], run["status"])
    st.caption(f"Data refreshed {run['finished_at'][:16].replace('T', ' ')} UTC ({status}). "
               "Prices: Yahoo Finance. NAV: REIT results reports. 10-year SGS: MAS. Not investment advice.")
