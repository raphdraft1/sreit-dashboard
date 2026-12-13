"""Print the latest pipeline run as Markdown (for the GitHub job summary) or JSON."""
import json
import sqlite3
import sys

ISSUE_KEYS = ["severity", "check", "ticker", "date", "message"]
db_path = sys.argv[1]
as_json = "--json" in sys.argv
conn = sqlite3.connect(db_path)
run = conn.execute("SELECT run_id, started_at, finished_at, status, summary FROM pipeline_runs "
                   "ORDER BY started_at DESC LIMIT 1").fetchone()
if run is None:
    print("No pipeline run recorded.")
    sys.exit(0)
run_id = run[0]
sources = conn.execute("SELECT source, ok, rows, message FROM source_status WHERE run_id = ? ORDER BY source",
                       (run_id,)).fetchall()
issues = conn.execute("SELECT severity, check_name, ticker, date, message FROM dq_issues WHERE run_id = ? "
                      "ORDER BY severity, check_name, ticker", (run_id,)).fetchall()
if as_json:
    print(json.dumps({"run_id": run_id, "started_at": run[1], "finished_at": run[2], "status": run[3],
                      "summary": json.loads(run[4] or "{}"),
                      "failed_sources": [s[0] for s in sources if not s[1]],
                      "issues": [dict(zip(ISSUE_KEYS, i, strict=True)) for i in issues]},
                     indent=2))
    sys.exit(0)
print(f"## Pipeline run {run_id}: **{run[3]}**\n")
print("| Source | OK | Rows | Note |\n|---|---|---|---|")
for s in sources:
    print(f"| {s[0]} | {'yes' if s[1] else 'NO'} | {s[2] or 0} | {(s[3] or '').replace('|', '/')[:120]} |")
print(f"\n### Data quality: {len(issues)} issue(s)\n")
for i in issues[:60]:
    print(f"- **{i[0]}** {i[1]} {i[2] or ''} {i[3] or ''}: {i[4]}")
