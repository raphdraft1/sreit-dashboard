"""One-off source check, run in GitHub Actions: does each ticker return data, and what does MAS serve?"""
import json
import sys
from pathlib import Path

import pandas as pd
import requests
import yfinance as yf

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (sreit-dashboard probe)"}

rows = []
uni = pd.concat([pd.read_csv("config/reits.csv", dtype=str), pd.read_csv("config/reserves.csv", dtype=str)])
for r in uni.itertuples(index=False):
    try:
        t = yf.Ticker(r.yahoo_symbol)
        h = t.history(start="2020-01-01", auto_adjust=False, actions=True)
        try:
            cur = t.fast_info["currency"]
        except Exception as e:  # noqa: BLE001
            cur = f"err:{e}"
        d = h["Dividends"][h["Dividends"] > 0] if len(h) else pd.Series(dtype=float)
        big = h["Close"].pct_change().abs() if len(h) else pd.Series(dtype=float)
        rows.append(dict(ticker=r.ticker, rows=len(h), first=str(h.index.min())[:10] if len(h) else None,
                         last=str(h.index.max())[:10] if len(h) else None,
                         close=float(h["Close"].iloc[-1]) if len(h) else None, currency=cur, n_div=int(len(d)),
                         last_div=str(d.index.max())[:10] if len(d) else None,
                         max_move=float(big.max()) if len(h) else None,
                         max_move_day=str(big.idxmax())[:10] if len(h) else None))
    except Exception as e:  # noqa: BLE001
        rows.append(dict(ticker=r.ticker, error=str(e)[:300]))
pd.DataFrame(rows).to_csv(out / "yahoo.csv", index=False)
h = yf.Ticker("9A4U.SI").history(start="2025-04-20", end="2025-05-15", auto_adjust=False, actions=True)
h.to_csv(out / "esr_consolidation_window.csv")

for name, url in {
    "mas_benchmark": "https://eservices.mas.gov.sg/statistics/fdanet/BenchmarkPricesAndYields.aspx",
    "mas_daily_prices": "https://eservices.mas.gov.sg/statistics/fdanet/SgsBenchmarkIssuePrices.aspx",
}.items():
    try:
        resp = requests.get(url, headers=H, timeout=40)
        (out / f"{name}.html").write_text(resp.text)
        (out / f"{name}.meta.json").write_text(json.dumps({"status": resp.status_code, "url": resp.url,
                                                           "len": len(resp.text)}))
    except Exception as e:  # noqa: BLE001
        (out / f"{name}.meta.json").write_text(json.dumps({"error": str(e)}))

try:
    resp = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv",
                        params={"id": "IRLTLT01SGM156N", "cosd": "2020-01-01"}, headers=H, timeout=40)
    (out / "fred.csv").write_text(resp.text)
except Exception as e:  # noqa: BLE001
    (out / "fred.err").write_text(str(e))
print(pd.DataFrame(rows).to_string())
