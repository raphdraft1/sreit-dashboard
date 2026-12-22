# Decisions

Plain-language notes on how this project is built and why. Each entry says what was chosen, what was rejected, and the reason.

## 1. Which REITs

**Chosen:** 18 Singapore-listed REITs across seven sectors (industrial, data centre, retail, office, diversified, healthcare, hospitality), all trading in Singapore dollars. Three reserves (Far East Hospitality Trust, AIMS APAC REIT, CapitaLand India Trust) are kept in `config/reserves.csv` in case one of the 18 delists or merges.

**Rejected:** Digital Core REIT, which trades in US dollars. Mixing currencies would make prices and yields hard to compare on one chart, so every REIT in the list trades in SGD.

**Judgement call:** Mapletree Industrial Trust (ME8U) is labelled *data centre*, not industrial, because about 57% of its assets were data centres at 31 March 2026. That gives the data centre sector two members instead of one.

**Ticker change:** ESR REIT consolidated its units 10-to-1 in 2025 and now trades as 9A4U (previously J91U). See section 6.

## 2. Where the data comes from

| Data | Source | Why |
|---|---|---|
| Daily closing price, distributions | Yahoo Finance via `yfinance` | Free, no API key, covers every SGX REIT back to 2020, and includes each distribution with its ex-date. |
| 10-year Singapore Government Securities yield | MAS "Benchmark Prices and Yields" page | The official source. Free and daily. |
| NAV per unit | REIT results reports, typed into `data/reference/nav_per_unit.csv` | No free API publishes NAV history. |

**Rejected for SGS yields:** FRED (the St Louis Fed's data service). It has a Singapore 10-year series, but requests from GitHub's servers timed out repeatedly, and it is monthly rather than daily.

**Rejected for NAV:**
- *yfinance's book value.* It is often missing for REITs, isn't per unit, and has no history.
- *Scraping results PDFs automatically.* Every REIT lays out its reports differently, so a parser would be fragile and would break silently.

Instead, each NAV figure was read from the REIT's own results announcement and recorded with its source link and announcement date. That's 274 figures from 2020 to 2026. New results come out twice a year (quarterly for some REITs), so adding a row by hand takes a few minutes.

**How MAS is read:** the MAS page is a web form, not an API. The pipeline loads the page, copies the hidden form fields, and submits the form asking for daily 10-year yields. MAS returns at most about a year per request, so the pipeline asks one calendar year at a time.

## 3. Storage: SQLite on a separate `data` branch

**Chosen:** one SQLite file (`sreit.db`, about 7 MB), rebuilt by the daily job and force-pushed to an orphan branch called `data`. The app downloads it from that branch.

**Why SQLite:** the whole dataset fits in one small file, it needs no server or account, and it works the same on a laptop, in GitHub Actions and on Streamlit Community Cloud. It also stays free forever.

**Why a separate branch:** committing a 7 MB binary to `main` every day would grow the repo's history by megabytes a week. Force-pushing an orphan branch keeps only the latest copy, so the repo stays small and the `main` history only shows code changes.

**Rejected:**
- *Free hosted Postgres* (Supabase, Neon). These need an account, a connection secret in two places, and their free tiers can pause inactive databases. That's a lot of moving parts for a 7 MB dataset.
- *Committing the DB to main.* This makes the repo history grow fast, as above.
- *CSV files.* They're easy to read but slower to query and don't enforce types or keys.

## 4. Database schema

Raw data and derived data are kept apart, so derived numbers can always be rebuilt from scratch.

- **Raw tables** (only ever added to or updated, never cleared): `reits`, `prices_daily`, `distributions`, `sgs_yield_daily`, `nav_reports`.
- **Derived table** (rebuilt every run): `metrics_daily`. It holds one row per REIT per trading day with yield, spread and P/NAV.
- **Run logs:** `pipeline_runs`, `source_status`, `dq_issues`. They record what happened on each run and which data-quality checks fired.

Every write is an upsert (insert or replace), so a failed download never deletes good data.

## 5. How the metrics are calculated

- **Trailing 12-month yield** = sum of distributions with an ex-date in the 365 days up to and including the day ÷ that day's close.
- **Spread** = (trailing yield − 10-year SGS yield) × 100, in basis points.
- **P/NAV** = close ÷ the latest NAV per unit *that had been published by that day.*

**No look-ahead:** a NAV only counts from the day it was announced, not from the end of the period it describes. If the announcement date is unknown, the code assumes 60 days after period end, which is the SGX deadline. This stops the history from using numbers investors couldn't have known at the time. Because of this rule, the first few weeks of January 2021 have no P/NAV: the December 2020 NAVs hadn't been announced yet.

**Known limit of the trailing yield:** it counts distributions by ex-date. REITs sometimes pay an "advanced distribution" before issuing new units. That can push one payment just outside the 12-month window, making the yield look low for a few months. For example, Keppel REIT shows 4.4% in December 2026 against about 6.5% for a full year of payouts. A forward-looking yield would avoid this, but it needs estimates. This project only uses distributions that have actually been paid.

## 6. Unit consolidations

ESR REIT consolidated every 10 units into 1 from 30 April 2025. Yahoo already adjusts ESR's past prices to the new unit count, but the NAV figures in older reports are per old unit. `data/reference/unit_actions.csv` records the event, and NAVs from before that date are multiplied by 10, so P/NAV stays comparable across the change. The price-jump quality check also ignores that day.

## 7. Refresh

**Chosen:** a GitHub Actions workflow (`.github/workflows/refresh.yml`) runs at 18:30 Singapore time every weekday. That's 1.5 hours after SGX closes, which leaves time for Yahoo to publish the close. It can also be started by hand.

Each run:
1. restores the last database from the `data` branch
2. downloads only the last 10 days of prices, plus any missing history
3. fetches SGS yields
4. rebuilds the metrics
5. runs the quality checks
6. publishes the database back to the `data` branch

**When a source is down:** the error is logged in `source_status`, the rest of the run carries on, and the last good data stays in place. The run is marked *partial*. If every price source fails, it is marked *failed*: the last good database is still published, and the job then fails on purpose so GitHub sends an email alert. The app never crashes because of this; it shows how old the data is.

**Timing in practice:** GitHub runs scheduled jobs when it has spare capacity, so the 18:30 run often starts several hours late (between 6 and 18 hours in the first week). That's fine here, because each run fetches the last 10 days and catches up on anything missed. The app shows the date of the latest close, so a late run is visible.

**Rejected:** cron on a personal machine (not always on), and paid schedulers. GitHub Actions is free for public repos.

## 8. Data-quality checks

Each check writes to `dq_issues`, and the *Data quality* page in the app shows the results.

| Check | What it catches |
|---|---|
| Missing days | A REIT has no close on a day most REITs traded (last 30 days). |
| Price outliers | A one-day move over 20% in the last 30 days, ignoring known unit actions. Older history isn't re-flagged every run, otherwise events like the March 2020 crash would show up forever. |
| Stale prices | No close for more than 5 days. |
| Stale NAV | Latest NAV is more than 7 months old, meaning a results report was probably missed. |
| NAV jumps | NAV per unit changed by more than 30% between reports. This usually means a typo or a unit action. |
| SGS yield | Missing for more than 10 days, or outside a plausible range. |
| Metric ranges | Yield outside 0–25% or P/NAV outside 0.1–3. |

## 9. App

**Chosen:** Streamlit on Streamlit Community Cloud. It's free, deploys straight from GitHub, and the app is plain Python. The charts use Plotly with a fixed colour per sector, so a sector keeps its colour on every page.

**Rejected:** a static site with pre-rendered charts (no interactive filters), and Dash or a JavaScript front end (more code for the same result).

## 10. Secrets

There are none. Every data source is public and needs no key. The workflow uses GitHub's built-in `github.token` to push the `data` branch, and `.streamlit/secrets.toml` is git-ignored in case one is ever needed.
