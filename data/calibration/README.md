# data/calibration/ — Issue #1: lock tickers (D5) and the decline threshold (D6)

**Owner:** Karl. **Approver:** Leo + team. **Status (2026-12-17):** all data fetched (48/48 Alpha Vantage items cached,
0 missing), calibration run on 2026-12-14, final proposal in [FINAL_PROPOSAL_issue1.md](FINAL_PROPOSAL_issue1.md),
**awaiting sign-off**. Nothing here changes `profiles/*.yaml` or `docs/decisions.md` until the team approves.

## Files

| File | What it does | Network |
|---|---|---|
| `common.py` | Cached, rate-limited GET helpers for Alpha Vantage, EDGAR and FRED; Alpha Vantage daily ledger | yes, cached |
| `fetch_av.py` | `--probe` tests free-tier access; `--universe` fetches prices → dividends → splits in that order; `--status` sends nothing | Alpha Vantage |
| `screen_universe.py` | Candidate companies from EDGAR by SIC code, with shares outstanding, public float and filing links | EDGAR (free) |
| `calibrate.py` | `--fetch-fred` gets commodity history and vintages; without flags runs the calibration **offline** from the cache | FRED / none |
| `universe_draft.yaml` | The draft ticker list used for calibration (not the official profiles) | – |
| `test_calibration.py` | Offline tests with made-up data | none |
| `check_parity.py` | Checks calibration against `pipeline/detect/events.py` (#8): same daily moves, same event counts per threshold pair | none |
| `FINAL_PROPOSAL_issue1.md` | The D5/D6/FRED-rule proposal with its numbers, for sign-off in #1 | – |
| `results/` | Outputs to commit as evidence (CSV, JSON). No keys are ever written here | – |

Raw API responses go to `data/cache/` (git-ignored). The #3 fetchers and the #4 snapshot builder should read
the same files (`data/cache/alpha_vantage/<FUNCTION>/<SYMBOL>.json`, `data/cache/fred/<SERIES>__<tag>.json`,
`data/cache/edgar/<hash>` + `_index.jsonl`) so no request is spent twice.

## Run order

```bash
source .venv/bin/activate
python -m unittest data.calibration.test_calibration -v           # offline
python -m data.calibration.fetch_av --probe                        # 6 Alpha Vantage requests, all reused later
python -m data.calibration.screen_universe --pool maya             # EDGAR only
python -m data.calibration.screen_universe --pool daniel
#   → shortlist by hand into universe_draft.yaml, sources in universe_sources.md
python -m data.calibration.screen_universe --texas-scan TICK1,TICK2
python -m data.calibration.fetch_av --status                       # what is still missing; sends nothing
python -m data.calibration.fetch_av --universe                     # stops by itself at the daily budget
python -m data.calibration.calibrate --fetch-fred                  # 6 FRED requests
python -m data.calibration.calibrate                               # offline → results/
python -m data.calibration.check_parity                            # offline; must print 0 differences
```

## Ticker selection method (D5)

**Maya, about 10 names: about 7 producers and 3 oilfield services, with both oil and gas exposure.**
1. Pool: US-listed (not OTC) companies under SIC 1311 (crude petroleum & natural gas), 1381 (drilling),
   1382 (exploration services), 1389 (oil & gas field services), from EDGAR.
2. Market capitalization **$300M–$2B (indicative)** = shares outstanding from the latest 10-K/10-Q cover
   (EDGAR XBRL, filed by 2026-12-09) × Alpha Vantage close on the last trading day ≤ 2026-12-09.
   Public float is shown as a **supplementary** column and is used only to order the shortlist before prices
   are fetched. It is not market capitalization.
3. Keep a company only if it files 10-K/10-Q/8-K on EDGAR, has a recent 10-Q, and has no unresolved merger,
   tender or delisting flag (read any flagged filing before deciding).
4. Oil vs gas and producer vs services: from the 10-K business description (cite the filing).
5. We do **not** call any company "thinly covered" unless we have evidence for it.

**Daniel, 4 names: 2 equity REITs, 1 commercial mortgage REIT, 1 CRE-exposed regional bank.**
1. Pool: US-listed companies under SIC 6798 (REITs) and 6021/6022 (national / state banks), from EDGAR.
2. REIT type and the bank's CRE exposure come from the 10-K (property types, loan-book composition). Cite the page.
3. At least one company has **verified** Texas/Houston exposure: properties or loans located there per the 10-K.
   `--texas-scan` counts mentions only to point us at the right pages. Headquarters state is not exposure.
4. No market-cap band is required for Daniel. Report market cap for information.

**Benchmarks stay XOP and XLRE (signed).** Limitation to document in the report: XLRE tracks large equity REITs,
so for a commercial mortgage REIT and a regional bank, "relative to XLRE" mixes sector moves with
rate/credit moves. Calibration reports Daniel's events with and without the relative condition, and per
ticker, so the effect is visible.

Every chosen ticker gets a row in `universe_sources.md`: name, CIK, role, market cap with its inputs and
dates, and the EDGAR links that support the role and any Texas/Houston claim.

## Threshold calibration method (D6)

- **Window:** every bar Alpha Vantage returns up to and including **2026-12-09**. The free key returns the latest
  100 bars, so the window is about July to Dec 9, 2026. **Dec 10 and Dec 11 are excluded**, because they are the
  evaluation mornings.
- **Daily move:** close ÷ split-adjusted previous close − 1, the same rule as `pipeline/detect/events.py` (Issue #8):
  a split dated after the previous bar up to this one divides the previous close by its factor, so a split is never a
  crash. An ex-dividend day is measured as traded and **flagged** (`ex_dividend` in `adjustments`), not subtracted, so a
  dividend-driven drop counts as an event exactly as it will in the live pipeline. Thresholds are compared unrounded.
  If dividends or splits are not cached yet, the run says so in `run_info.json`. It never silently skips them.
- **Grid:** absolute drop ∈ {−3, −4, −5, −6, −7, −8, −10}% and/or drop relative to the benchmark ∈ {−2, −3, −5} points.
- **Per reader and setting:** events, events per trading day and per month (×21), share of days with no event,
  busiest day, days with more than 5 events, events per ticker.
- **Indicative target:** 0.5–2 alerts per trading day per analyst. It is not a hard rule, and quiet days are fine.
  For Maya, `maya_combined_grid.csv` adds commodity alerts to equity alerts.
- **Commodities, calibrated separately:** FRED `DCOILWTICO`, `DCOILBRENTEU`, `DHHNGSP`, **values as known on
  2026-12-09** (FRED real-time period = that day, so no later revision is used), from 2021-12-01. Absolute
  threshold only, because there is no benchmark.
- **Point-in-time availability:** FRED vintages from 2026-07-01 give each value's first publication date. A value counts as
  available on morning M **only if it was first published on a calendar day before M**. A release dated M itself
  may have come out after 06:00 ET, so it is not counted. The run reports the lag and the latest commodity value
  known at Dec 10 and Dec 11, 06:00 ET.
- Results go to `results/`. The recommendation is written by a person after reading them, then approved by Leo.

## Alpha Vantage access and request budget

Verified from alphavantage.co (documentation, support and premium pages, read 2026-12-12), not yet tested with a key:
- Free tier: **25 requests/day**. A per-minute limit is not stated, so requests here are spaced 15 s apart.
- `TIME_SERIES_DAILY` compact (latest 100 bars) is free. Full history and `TIME_SERIES_DAILY_ADJUSTED` are **premium**.
- `NEWS_SENTIMENT` and `OVERVIEW` are labeled **premium**.
- `SPLITS`, `DIVIDENDS`, `ETF_PROFILE`, `WTI`/`BRENT`/`NATURAL_GAS` have no premium label, but the docs do not say
  they are free. `--probe` checks this and records what came back in `results/av_endpoint_probe.json`.
- The support page mentions "unlimited API requests for verified open-source or educational projects" but gives
  no application process. It could be requested by email to support (Karl's decision); **nothing here depends on it.**
- One key only. We do not pool keys or work around the limit. The ledger stops at 25 per US/Eastern day.

Reconciled with the draft universe (`universe_draft.yaml`: 14 names + XOP + XLRE):

| Day (ET) | Requests | What | Command |
|---|---|---|---|
| 2026-12-12 (done) | 25/25 | 6 probe; prices for 19 candidates (14 Maya, 5 Daniel) | – |
| 2026-12-13 (done) | 25/25 | GRNT price check, TRTX prices, dividends, first splits. DEC's price request hit the provider's burst limit | `fetch_av --universe` |
| 2026-12-14 (done) | 9/25 | DEC prices + the last 8 splits; `fetch_av --status` then showed 48 needed, 48 cached | `fetch_av --universe` (scheduled 15:00 ET) |

Planned: **33 required.** Actual spend: 25 + 25 + 9 = 59 requests over three days, all within the daily limit (ledger: `data/cache/alpha_vantage/_ledger.json`). The optional requests (ABR dividends and splits, an Alpha Vantage `WTI` check) were dropped. If DEC fails its check, GRNT takes its slot, and the count is unchanged.
Nothing is requested for names set aside (AMPY, EPSN, REI, CLB, NBR, TXCP). Their prices were the only spend.
FRED: 6 requests (done). EDGAR: a few hundred, free, at no more than 5/second.

## News if `NEWS_SENTIMENT` is unavailable (options for Leo; architecture unchanged)

1. EDGAR 8-K filings and their press-release exhibits (EX-99.1) as the company-news layer. This is already a signed source.
2. Planted news documents for the trap cases. This is already planned.
3. A different free news source. That would be a **new data source**, which per E1 needs a person's approval and a
   decision/architecture PR. It is not done here.
