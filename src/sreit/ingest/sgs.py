"""10-year Singapore Government Securities yield from MAS.

MAS publishes daily benchmark yields on an ASP.NET page with no API key. The
pipeline replays the page's own form post and parses the results table. If MAS
is down, nothing is overwritten: metrics keep using the last stored yield and
the stale-yield check raises a warning after 10 days.
"""
from __future__ import annotations

import logging
import re
from datetime import UTC, date, datetime

import pandas as pd
import requests
from bs4 import BeautifulSoup

log = logging.getLogger(__name__)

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
    """Return date, yield_pct from the MAS results table.

    MAS prints the date across three cells (year, month, day) and fills the
    year and month only on the first row of each block, so they carry forward.
    """
    soup = BeautifulSoup(html, "lxml")
    table = next((t for t in soup.find_all("table")
                  if "10-Year Bond Yield" in t.get_text(" ", strip=True)), None)
    if table is None:
        raise ValueError("no 10-year yield table in the MAS response")
    rows, year, month = [], None, None
    for tr in table.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
        if len(cells) < 4 or not re.fullmatch(r"\d{1,2}", cells[2]):
            continue
        year = cells[0] or year
        month = cells[1] or month
        try:
            value = float(cells[3])
        except ValueError:
            continue   # blank or "-" on days with no quote
        rows.append({"date": pd.to_datetime(f"{year} {month} {cells[2]}", format="%Y %b %d"), "yield_pct": value})
    if not rows:
        raise ValueError("MAS table had no yield rows")
    df = pd.DataFrame(rows).drop_duplicates("date", keep="last").sort_values("date")
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    return df.reset_index(drop=True)


def fetch_mas_10y(start: str) -> pd.DataFrame:
    """Daily 10-year SGS benchmark yield from MAS, one calendar year per request.

    MAS returns at most one year of daily rows per query, so longer ranges are
    split into yearly chunks.
    """
    first_day = pd.Timestamp(start).date()
    today = datetime.now(UTC).date()
    frames = []
    with requests.Session() as s:
        s.headers.update(HEADERS)
        for year in range(first_day.year, today.year + 1):
            page = s.get(MAS_URL, timeout=TIMEOUT)
            page.raise_for_status()
            lo = max(first_day, date(year, 1, 1))
            hi = min(today, date(year, 12, 31))
            resp = s.post(MAS_URL, data=mas_form(lo, hi, _hidden_fields(page.text)), timeout=TIMEOUT * 2)
            resp.raise_for_status()
            frames.append(parse_mas_table(resp.text))
    df = pd.concat(frames).drop_duplicates("date", keep="last").sort_values("date")
    return df[df["date"] >= first_day.strftime("%Y-%m-%d")].reset_index(drop=True)


def fetch_sgs(start: str) -> tuple[pd.DataFrame, str]:
    """Returns (rows, source label). The loop makes it easy to add a second source later."""
    now = datetime.now(UTC).isoformat(timespec="seconds")
    errors = []
    for label, fn in (("mas_daily", fetch_mas_10y),):
        try:
            df = fn(start)
            return df.assign(source=label, ingested_at=now), label
        except Exception as err:
            log.warning("SGS source %s failed: %s", label, err)
            errors.append(f"{label}: {err}")
    raise RuntimeError("; ".join(errors))
