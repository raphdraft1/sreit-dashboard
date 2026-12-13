"""Daily pipeline: ingest -> transform -> quality checks, all into data/sreit.db.

Run with:  python -m sreit.pipeline            (from the repo root, with src on PYTHONPATH)
A source that fails is logged and skipped; the last good data stays in place.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from . import config, db, quality
from .ingest import nav as nav_ingest
from .ingest import prices as price_ingest
from .ingest import sgs as sgs_ingest
from .transform.metrics import build_metrics

log = logging.getLogger("sreit.pipeline")
SGT = ZoneInfo("Asia/Singapore")


def _start_for(conn, table: str, date_col: str, where: str = "", params: tuple = ()) -> str:
    row = conn.execute(f"SELECT MAX({date_col}) FROM {table} {where}", params).fetchone()
    if row and row[0]:
        return (pd.Timestamp(row[0]) - timedelta(days=config.REFETCH_DAYS)).strftime("%Y-%m-%d")
    return config.HISTORY_START


def run(db_path=config.DB_PATH, include_reserves: bool = False, skip_network: bool = False) -> dict:
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:6]
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    today = datetime.now(SGT).date()
    conn = db.connect(db_path)
    db.init_db(conn)
    db.upsert(conn, "pipeline_runs", pd.DataFrame([{"run_id": run_id, "started_at": started, "status": "running"}]))

    universe = config.load_universe(include_reserves)
    db.upsert(conn, "reits", universe[["ticker", "yahoo_symbol", "name", "sector", "fy_end_month", "notes"]])
    statuses: list[dict] = []

    def record(source: str, ok: bool, rows: int = 0, message: str = "") -> None:
        statuses.append({"run_id": run_id, "source": source, "ok": int(ok), "rows": rows, "message": message[:500]})

    # 1. NAV reference file (local, always available)
    actions = nav_ingest.load_unit_actions()
    try:
        nav_rows = nav_ingest.restate_nav(nav_ingest.load_nav_csv(), actions)
        nav_rows = nav_rows[nav_rows["ticker"].isin(universe["ticker"])]
        record("nav_csv", True, db.upsert(conn, "nav_reports", nav_rows))
    except Exception as err:
        log.exception("NAV load failed")
        record("nav_csv", False, message=str(err))

    if not skip_network:
        # 2. Prices and distributions, one REIT at a time so one failure doesn't stop the rest
        for r in universe.itertuples(index=False):
            source = f"yahoo:{r.ticker}"
            try:
                start = _start_for(conn, "prices_daily", "date", "WHERE ticker = ?", (r.ticker,))
                hist = price_ingest.fetch_history(r.yahoo_symbol, start)
                prices, dists = price_ingest.split_history(r.ticker, hist)
                n = db.upsert(conn, "prices_daily", prices)
                db.upsert(conn, "distributions", dists)
                record(source, True, n, f"from {start}")
            except Exception as err:
                log.error("%s failed: %s", source, err)
                record(source, False, message=str(err))
            time.sleep(0.5)

        # 3. 10-year SGS yield
        try:
            start = _start_for(conn, "sgs_yield_daily", "date")
            rows, label = sgs_ingest.fetch_sgs(start)
            record("sgs10y", True, db.upsert(conn, "sgs_yield_daily", rows), label)
        except Exception as err:
            log.error("SGS failed: %s", err)
            record("sgs10y", False, message=str(err))

    # 4. Transform: rebuild metrics from everything stored (cheap at this size)
    prices = db.read(conn, "SELECT ticker, date, close FROM prices_daily")
    dists = db.read(conn, "SELECT ticker, ex_date, amount FROM distributions")
    sgs = db.read(conn, "SELECT date, yield_pct, source FROM sgs_yield_daily")
    nav = db.read(conn, "SELECT * FROM nav_reports")
    metrics = pd.DataFrame()
    if not prices.empty:
        try:
            metrics = build_metrics(prices, dists, sgs[["date", "yield_pct"]], nav, start=config.METRICS_START)
            record("metrics", True, db.replace_table(conn, "metrics_daily", metrics))
        except Exception as err:
            log.exception("metrics failed; keeping previous metrics")
            record("metrics", False, message=str(err))

    # 5. Data quality
    issues = quality.run_all(prices, nav, sgs, metrics, actions, today, list(universe["ticker"]))
    if not issues.empty:
        db.upsert(conn, "dq_issues", issues.assign(run_id=run_id))
    db.upsert(conn, "source_status", pd.DataFrame(statuses))

    failed = [s["source"] for s in statuses if not s["ok"]]
    price_sources = [s for s in statuses if s["source"].startswith("yahoo:")]
    if not failed:
        status = "ok"
    elif price_sources and not any(s["ok"] for s in price_sources):
        status = "failed"   # no fresh prices at all: the stored data is kept, but someone should look
    else:
        status = "partial"
    summary = {
        "sources_ok": len(statuses) - len(failed), "sources_failed": failed,
        "dq_errors": int((issues["severity"] == "error").sum()) if not issues.empty else 0,
        "dq_warnings": int((issues["severity"] == "warning").sum()) if not issues.empty else 0,
        "latest_date": prices["date"].max() if not prices.empty else None,
    }
    db.upsert(conn, "pipeline_runs", pd.DataFrame([{
        "run_id": run_id, "started_at": started, "status": status, "summary": json.dumps(summary),
        "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}]))
    conn.execute("VACUUM")
    conn.close()
    return {"run_id": run_id, "status": status, **summary}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=str(config.DB_PATH))
    parser.add_argument("--include-reserves", action="store_true")
    parser.add_argument("--skip-network", action="store_true", help="rebuild metrics from stored data only")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    result = run(args.db, args.include_reserves, args.skip_network)
    print(json.dumps(result, indent=2))
    # Exit non-zero only when no prices could be fetched; the workflow still publishes the last good data.
    return 1 if result["status"] == "failed" else 0


if __name__ == "__main__":
    sys.exit(main())
