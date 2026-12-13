"""10-year Singapore Government Securities yield.

Primary source: MAS daily SGS benchmark yields.
Fallback: the OECD monthly long-term rate for Singapore, published on FRED (no key needed).
Each stored row records its source so the app can say which one it is showing.
"""
from __future__ import annotations

import io
import logging
from datetime import datetime, timezone

import pandas as pd
import requests

log = logging.getLogger(__name__)

FRED_SERIES = "IRLTLT01SGM156N"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
TIMEOUT = 30
HEADERS = {"User-Agent": "sreit-dashboard/1.0 (portfolio project; daily batch)"}


def fetch_mas_10y(start: str) -> pd.DataFrame:
    """Daily 10-year SGS benchmark yield from MAS. Returns columns date, yield_pct."""
    raise NotImplementedError("MAS parser not wired up yet")


def fetch_fred_10y(start: str) -> pd.DataFrame:
    """Monthly OECD long-term rate for Singapore. Dated to the first of each month."""
    resp = requests.get(FRED_URL, params={"id": FRED_SERIES, "cosd": start}, headers=HEADERS, timeout=TIMEOUT)
    resp.raise_for_status()
    raw = pd.read_csv(io.StringIO(resp.text))
    date_col = raw.columns[0]
    df = pd.DataFrame({"date": pd.to_datetime(raw[date_col]).dt.strftime("%Y-%m-%d"),
                       "yield_pct": pd.to_numeric(raw[FRED_SERIES], errors="coerce")}).dropna()
    if df.empty:
        raise ValueError("FRED returned no observations")
    return df


def fetch_sgs(start: str) -> tuple[pd.DataFrame, str]:
    """Try MAS first, then FRED. Returns (rows, source label). Raises only if both fail."""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    errors = []
    for label, fn in (("mas_daily", fetch_mas_10y), ("fred_oecd_monthly", fetch_fred_10y)):
        try:
            df = fn(start)
            return df.assign(source=label, ingested_at=now), label
        except Exception as err:
            log.warning("SGS source %s failed: %s", label, err)
            errors.append(f"{label}: {err}")
    raise RuntimeError("; ".join(errors))
