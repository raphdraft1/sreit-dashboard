"""Daily closes and distributions from Yahoo Finance via yfinance."""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

import pandas as pd

log = logging.getLogger(__name__)


def fetch_history(symbol: str, start: str, retries: int = 3, pause: float = 2.0) -> pd.DataFrame:
    """Return a frame indexed by date with Close, Volume and Dividends. Raises after retries."""
    import yfinance as yf  # imported lazily so tests and the app don't need network libraries

    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            hist = yf.Ticker(symbol).history(start=start, auto_adjust=False, actions=True)
            if hist is None or hist.empty:
                raise ValueError(f"no rows returned for {symbol}")
            return hist
        except Exception as err:  # yfinance raises many exception types
            last_err = err
            log.warning("%s attempt %d/%d failed: %s", symbol, attempt, retries, err)
            time.sleep(pause * attempt)
    raise RuntimeError(f"{symbol}: {last_err}")


def split_history(ticker: str, hist: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Turn a yfinance history frame into prices_daily and distributions rows."""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    idx = pd.to_datetime(hist.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    dates = idx.strftime("%Y-%m-%d")

    prices = pd.DataFrame({
        "ticker": ticker,
        "date": dates,
        "close": hist["Close"].to_numpy(dtype=float),
        "volume": hist.get("Volume", pd.Series(index=hist.index, dtype=float)).fillna(0).astype("int64").to_numpy(),
        "ingested_at": now,
    }).dropna(subset=["close"])
    prices = prices[prices["close"] > 0]

    divs = hist.get("Dividends", pd.Series(0.0, index=hist.index)).to_numpy(dtype=float)
    distributions = pd.DataFrame({"ticker": ticker, "ex_date": dates, "amount": divs, "ingested_at": now})
    distributions = distributions[distributions["amount"] > 0]
    return prices.reset_index(drop=True), distributions.reset_index(drop=True)
