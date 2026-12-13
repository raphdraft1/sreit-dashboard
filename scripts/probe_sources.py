"""One-off source check, run in GitHub Actions: what does the MAS postback return?"""
import json
import sys
import traceback
from datetime import date
from pathlib import Path

import requests

sys.path.insert(0, "src")
from sreit.ingest import sgs  # noqa: E402

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
with requests.Session() as s:
    s.headers.update(sgs.HEADERS)
    first = s.get(sgs.MAS_URL, timeout=60)
    form = sgs.mas_form(date(2026, 10, 1), date.today(), sgs._hidden_fields(first.text))
    resp = s.post(sgs.MAS_URL, data=form, timeout=120)
    (out / "mas_post.html").write_text(resp.text)
    (out / "mas_post.meta.json").write_text(json.dumps({"status": resp.status_code, "len": len(resp.text),
                                                        "ctype": resp.headers.get("content-type")}))
for name, fn in (("mas", sgs.fetch_mas_10y), ("fred", sgs.fetch_fred_10y)):
    try:
        df = fn("2020-01-01")
        df.to_csv(out / f"{name}_parsed.csv", index=False)
    except Exception:  # noqa: BLE001
        (out / f"{name}_error.txt").write_text(traceback.format_exc())
