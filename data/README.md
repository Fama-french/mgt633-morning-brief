# data/ — frozen snapshots of public data (+ planted traps)

Everything the AI is allowed to see on a given morning. **Tests and demos always run on a frozen
snapshot. They never fetch live data.** This keeps runs repeatable, avoids hindsight, and respects free-tier limits.

**Owner:** Karl (real data) · Anna (planted traps). **Format:** [docs/architecture.md](../docs/architecture.md), Contract 1.

## Layout

```
data/snapshots/2026-12-10/
  manifest.json
  prices/<TICKER>.json        (stocks, XOP, XLRE; commodities are FRED series in macro/, see below)
  corporate_actions/<TICKER>.json
  macro/<SERIES>.json
  sources.jsonl          ← the normalized list of every document (real + planted)
  planted/               ← trap documents, fictional tickers, "planted": true
```

## Sources & limits

| Source | What | Key? | Limits / gotchas |
|---|---|---|---|
| Alpha Vantage | Daily prices (`TIME_SERIES_DAILY`, compact = latest 100 bars, as traded) for ~14 stocks + XOP + XLRE, `SPLITS`, `DIVIDENDS` | Free key in `.env` | **25 requests/day** on the free tier. Fetch once, save, never re-fetch. **One key; no pooling of teammates' keys.** `NEWS_SENTIMENT` and adjusted prices are **premium** (see "News") |
| SEC EDGAR | Recent filings per company (`data.sec.gov/submissions/CIK##########.json`), filing documents and EX-99 press releases | No key, but **User-Agent with contact info required** (`EDGAR_USER_AGENT` in `.env`) | ≤10 requests/second (we use ≤5) |
| FRED | Crude & gas (`DCOILWTICO`, `DCOILBRENTEU`, `DHHNGSP`), Treasury yields, fed funds, credit spreads | Free key in `.env` | Values **as known that morning** via `realtime_start`/`realtime_end` (no later revisions). Which date to use is configurable pending a team decision (see "FRED: which date") |

Commodity prices come from **FRED**. Alpha Vantage's `WTI`/`BRENT`/`NATURAL_GAS` data is documented as "retrieved from FRED",
so it is not more timely, and it has no vintage history to prove when a value became available. Keeping commodities
out of `prices/` also avoids a name clash: `WTI` is a draft universe ticker (W&T Offshore).

## Fetching (Issue #3)

Fetchers live in `pipeline/fetch/` and return raw JSON. `snapshot.py` (#4) trims to `as_of` and normalizes.
Run from the repo root with the virtual environment active. `data/calibration/universe_draft.yaml` and
`data/calibration/results/` arrive with the Issue #1 PR; until then use `--universe profiles` (placeholder tickers
such as `OG1` are refused, never requested) or any YAML with the same shape.

```bash
# Alpha Vantage: see what is missing (sends nothing), then fetch within today's budget
python -m pipeline.fetch.alpha_vantage --universe data/calibration/universe_draft.yaml --plan
python -m pipeline.fetch.alpha_vantage --universe data/calibration/universe_draft.yaml
# FRED: series as known for a snapshot date
python -m pipeline.fetch.fred --series DCOILWTICO,DCOILBRENTEU,DHHNGSP,DGS10,BAMLC0A0CM,FEDFUNDS --snapshot-date 2026-12-10
# EDGAR: filings accepted before the 06:00 ET cutoff, with press-release exhibits
python -m pipeline.fetch.edgar --tickers HPK,IVT --since 2026-09-01 --until 2026-12-10T06:00:00-05:00 --exhibits
# Evidence that a re-run makes 0 API calls (network blocked during the check)
python -m pipeline.fetch.rerun_check --universe data/calibration/universe_draft.yaml
# Offline tests
python -m unittest pipeline.fetch.test_fetch -v
```

**Cache.** Every response is saved under `data/cache/` (git-ignored) and never requested again:
`alpha_vantage/<FUNCTION>/<SYMBOL>.json`, `fred/<SERIES>__asof_<date>.json`, `edgar/<hash>.json|.txt` (URL list in
`edgar/_index.jsonl`). Re-running anything makes **0 new API calls** for what is cached. Replies that are messages
instead of data (premium notice, rate-limit note, error) are not cached. Files are written to a temporary name and then
renamed, so an interrupted run leaves no half-written files. One cached file per symbol is right for frozen snapshots
dated on or before the fetch date. A snapshot dated later would need a new, dated cache file.

**Keys.** `ALPHA_VANTAGE_API_KEY`, `FRED_API_KEY` and `EDGAR_USER_AGENT` are read only from `.env` (via `pipeline/config.py`).
They never appear in cache files, file names, printed output or error messages, and the tests check this.

## Request budget (Alpha Vantage free tier, 25/day)

- A ledger (`data/cache/alpha_vantage/_ledger.json`) counts every request sent per US/Eastern day, including failed
  ones. Fetching stops by itself at 25 (or a lower `--budget`). Requests are spaced 15 s apart because the free
  per-minute limit is not documented.
- Order: prices first, then dividends, then splits, so a day cut short still yields the most useful data.
- Placeholder tickers in `profiles/*.yaml` (`OG1`, `CRE1`, …) are refused, so they never spend requests.
- One full universe = 16 symbols × 3 (prices, dividends, splits) = **48 requests ≈ 2 days**. Because compact prices
  fetched after Dec 11 already cover both locked mornings, the **2026-12-11 snapshot needs 0 extra requests**. In practice
  the Issue #1 calibration fetches this exact data (scheduled 2026-12-12 → 12-14), so **#3 and #4 need no new Alpha Vantage requests**.
- Do not run two Alpha Vantage fetches at the same time (they share one ledger).

## News (limitation and recommended fallback; pending Leo's decision)

`NEWS_SENTIMENT` is premium: on 2026-12-12 the free key returned "This is a premium endpoint"
(`data/calibration/results/av_endpoint_probe.json`). `alpha_vantage.news()` therefore returns `status: "unavailable"`
instead of failing. **Recommended fallback, which needs no architecture change:** company news = EDGAR 8-K press-release exhibits
(EX-99.x, via `edgar.press_releases()`, `type: "filing"`, `origin: "edgar"`), plus Anna's planted news documents for
the trap cases. A different news provider would be a new data source and needs a person's approval (autonomy table,
E1). This is not done here.

## EDGAR times

`published_at` for a filing = its SEC acceptance time. The submissions field `acceptanceDateTime` is true UTC
(checked 2026-12-12 against the "Accepted" time on filing index pages, e.g. `2026-11-23T11:45:42Z` = 06:45:42 EST).
`edgar.recent_filings()` converts it to US/Eastern with an offset, and cuts on the exact time, so a filing accepted at
07:30 ET is not in that morning's 06:00 snapshot.

## FRED: which date (configurable; proposed change not applied)

`docs/architecture.md` (Contract 1) says to use the snapshot date as the FRED real-time date. FRED dates releases by
day, not time, so a value first published on the snapshot date itself may have appeared after 06:00 ET. Evidence:
- Commodities: no daily value was published on its own observation day (Jul–Dec 2026), and the latest value known at
  06:00 ET on Dec 10 and Dec 11 was Dec 8 (`data/calibration/results/fred_publication_lag.json`).
- With the snapshot date (`as_of_date`), the 2026-12-10 snapshot would contain `BAMLC0A0CM` **dated 2026-12-10**
  (a value that cannot have existed at 06:00 ET that morning), and `DGS10` dated Dec 9 (4.92). With the day before
  (`day_before`) the latest values are Dec 9 and Dec 8 (5.01).

`fred.py` supports both: `FRED_AS_KNOWN_RULE=as_of_date` (default, the current contract) or `day_before`
(proposed), or `--rule`. Data for both rules and both mornings is cached. Switching the default is a
**Contract change** for the team. Whatever the rule, `snapshot.py` (#4) should also drop any observation dated on or after
the snapshot date.

## Rules
- Only bars/documents published **before `as_of`** go in a snapshot (`snapshot.py` enforces this).
- Planted documents: **fictional companies and tickers only** (e.g., "Prairie Ridge Resources, PRRX"), `"planted": true`, `"origin": "team"`.
  They test traps the real morning may not contain. The report must say clearly which cases are planted.
- Commit snapshots (they are small public JSON). **Never commit `.env` or anything containing a key.**

## Done when
- [ ] `2026-12-10` snapshot (main) and `2026-12-11` snapshot (time-order test) committed with manifest
- [ ] The 5 planted traps added (ex-dividend, sources disagree, rumor vs filing, hidden instruction, drop with no news)
- [ ] `python -m pipeline.fetch.snapshot --date 2026-12-10 --check` passes (no future-dated sources, every source has a URL)
