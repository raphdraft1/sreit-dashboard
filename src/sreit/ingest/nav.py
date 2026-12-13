"""NAV per unit from the hand-kept reference CSV, restated for unit consolidations."""
from __future__ import annotations

import pandas as pd

from ..config import NAV_PUBLICATION_LAG_DAYS, REFERENCE_DIR

REQUIRED = ["ticker", "period_end", "nav_per_unit", "currency", "announced_date", "source_url", "notes"]


def load_nav_csv(path=REFERENCE_DIR / "nav_per_unit.csv") -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"ticker": str, "announced_date": str, "notes": str, "source_url": str})
    missing = set(REQUIRED) - set(df.columns)
    if missing:
        raise ValueError(f"nav_per_unit.csv is missing columns: {sorted(missing)}")
    return df


def load_unit_actions(path=REFERENCE_DIR / "unit_actions.csv") -> pd.DataFrame:
    return pd.read_csv(path, dtype={"ticker": str})


def restate_nav(nav: pd.DataFrame, actions: pd.DataFrame) -> pd.DataFrame:
    """Put every NAV on today's unit basis and work out when each NAV became public.

    Yahoo back-adjusts prices for consolidations and splits, so NAVs reported
    before a consolidation must be scaled the same way or P/NAV jumps tenfold.
    """
    out = nav.copy()
    out["period_end"] = pd.to_datetime(out["period_end"])
    out["nav_reported"] = out["nav_per_unit"].astype(float)
    factor = pd.Series(1.0, index=out.index)
    for act in actions.itertuples(index=False):
        hit = (out["ticker"] == act.ticker) & (out["period_end"] < pd.Timestamp(act.effective_date))
        factor[hit] *= float(act.nav_multiplier)
    out["nav_per_unit"] = out["nav_reported"] * factor

    announced = pd.to_datetime(out["announced_date"], errors="coerce")
    fallback = out["period_end"] + pd.Timedelta(days=NAV_PUBLICATION_LAG_DAYS)
    out["available_from"] = announced.fillna(fallback)

    return pd.DataFrame({
        "ticker": out["ticker"],
        "period_end": out["period_end"].dt.strftime("%Y-%m-%d"),
        "nav_reported": out["nav_reported"],
        "nav_per_unit": out["nav_per_unit"].round(6),
        "announced_date": announced.dt.strftime("%Y-%m-%d"),
        "available_from": out["available_from"].dt.strftime("%Y-%m-%d"),
        "source_url": out["source_url"],
        "notes": out["notes"],
    })
