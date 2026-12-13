"""10-year Singapore Government Securities yield.

Primary source: MAS daily SGS benchmark yields.
Fallback: the OECD monthly long-term rate for Singapore, published on FRED (no key needed).
Each stored row records its source so the app can say which one it is showing.
"""
from __future__ import annotations

import io
import logging
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd
import requests
from bs4 import BeautifulSoup

log = logging.getLogger(__name__)

FRED_SERIES = "IRLTLT01SGM156N"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
TIMEOUT = 60
HEADERS = {"User-Agent": "sreit-dashboard/1.0 (portfolio project; daily batch)"}


MAS_URL = "https://eservices.mas.gov.sg/statistics/fdanet/BenchmarkPricesAndYields.aspx"
_FORM = "ctl00$ContentPlaceHolder1$"


def _hidden_fields(html: str) -> dict[str, str]:
    soup = BeautifulSoup(html, "lxml")
    return {i["name"]: i.get("value", "") for i in soup.find_all("input", type="hidden") if i.get("name")}


def mas_form(start: date, end: date, hidden: dict[str, str]) -> dict[str, str]:
    """Build the ASP.NET postback that MAS's 'Display' button sends for daily 10-year yields."""
    return {
        **hidden,
        _FORM + "StartYearDropDownList": str(start.year),
        _FORM + "StartMonthDropDownList": str(start.month),
        _FORM + "EndYearDropDownList": str(end.year),
        _FORM + "EndMonthDropDownList": str(end.month),
        _FORM + "FrequencyDropDownList": "D",
        _FORM + "TenYearBondYieldCheckBox": "on",
        _FORM + "DisplayButton": "Display",
    }


def parse_mas_table(html: str) -> pd.DataFrame:
    """Find the results table and return date, yield_pct.

    MAS prints Year / Month / Day in separate columns and only fills the year
    (and month) on the first row of each block, so those are forward-filled.
    """
    tables = pd.read_html(io.StringIO(html))
    for t in tables:
        t = t.copy()
        t.columns = [" ".join(str(x) for x in c) if isinstance(c, tuple) else str(c) for c in t.columns]
        lower = {c: c.lower() for c in t.columns}
        ycol = next((c for c in t.columns if "10" in lower[c] and "yield" in lower[c]), None)
        if ycol is None:
            ycol = next((c for c in t.columns if "10-year" in lower[c] or "10 year" in lower[c]), None)
        if ycol is None:
            continue
        cols = {k: next((c for c in t.columns if lower[c].strip().startswith(k)), None) for k in ("year", "month", "day")}
        if all(cols.values()):
            parts = t[[cols["year"], cols["month"], cols["day"]]].replace("", np.nan).ffill()
            dates = pd.to_datetime(parts.astype(str).agg(" ".join, axis=1), errors="coerce", format="mixed")
        else:
            dates = pd.to_datetime(t.iloc[:, 0], errors="coerce", dayfirst=True, format="mixed")
        out = pd.DataFrame({"date": dates, "yield_pct": pd.to_numeric(t[ycol], errors="coerce")}).dropna()
        if len(out) >= 1:
            out["date"] = out["date"].dt.strftime("%Y-%m-%d")
            return out.drop_duplicates("date", keep="last").reset_index(drop=True)
    raise ValueError("no table with a 10-year yield column in the MAS response")


def fetch_mas_10y(start: str) -> pd.DataFrame:
    """Daily 10-year SGS benchmark yield from MAS. Returns columns date, yield_pct."""
    with requests.Session() as s:
        s.headers.update(HEADERS)
        first = s.get(MAS_URL, timeout=TIMEOUT)
        first.raise_for_status()
        form = mas_form(pd.Timestamp(start).date(), date.today(), _hidden_fields(first.text))
        resp = s.post(MAS_URL, data=form, timeout=TIMEOUT * 2)
        resp.raise_for_status()
    return parse_mas_table(resp.text)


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
