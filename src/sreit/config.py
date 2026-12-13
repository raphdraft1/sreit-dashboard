"""Paths and settings shared by the pipeline and the app."""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"
REFERENCE_DIR = ROOT / "data" / "reference"
DB_PATH = Path(os.environ.get("SREIT_DB_PATH", ROOT / "data" / "sreit.db"))

HISTORY_START = "2020-01-01"   # one extra year so the first TTM yields (Jan 2021) are complete
METRICS_START = "2021-01-01"
REFETCH_DAYS = 10              # re-pull recent days each run to pick up late corrections

# Data quality thresholds
STALE_NAV_DAYS = 214           # about 7 months: one missed half-yearly report
STALE_PRICE_DAYS = 5
STALE_SGS_DAYS = 10
OUTLIER_DAILY_MOVE = 0.20      # a 20% one-day move in a REIT is almost always a data error
NAV_JUMP = 0.30
NAV_PUBLICATION_LAG_DAYS = 60  # assumed gap between period end and results when the date is unknown


def load_universe(include_reserves: bool = False) -> pd.DataFrame:
    frames = [pd.read_csv(CONFIG_DIR / "reits.csv", dtype=str)]
    if include_reserves:
        frames.append(pd.read_csv(CONFIG_DIR / "reserves.csv", dtype=str))
    return pd.concat(frames, ignore_index=True).fillna("")
