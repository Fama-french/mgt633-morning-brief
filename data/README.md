# data/ — frozen snapshots of public data (+ planted traps)

Everything the AI is allowed to see on a given morning. **Tests and demos always run on a frozen
snapshot. They never fetch live data.** This keeps runs repeatable, avoids hindsight, and respects free-tier limits.

**Owner:** Carl (real data) · Anna (planted traps). **Format:** [docs/architecture.md](../docs/architecture.md), Contract 1.

## Layout

```
data/snapshots/2026-12-10/
  manifest.json
  prices/<TICKER>.json
  corporate_actions/<TICKER>.json
  macro/<SERIES>.json
  sources.jsonl          ← the normalized list of every document (real + planted)
  planted/               ← trap documents, fictional tickers, "planted": true
```

## Sources & limits

| Source | What | Key? | Limits / gotchas |
|---|---|---|---|
| Alpha Vantage | Daily prices (`TIME_SERIES_DAILY`), `NEWS_SENTIMENT`, `SPLITS`, `DIVIDENDS` | Free key in `.env` | **~25 requests/day** on the free tier. Fetch once, save, never re-fetch. Spread fetching across teammates' keys if needed |
| SEC EDGAR | Recent filings per company (`data.sec.gov/submissions/CIK##########.json`), filing text | No key, but **User-Agent with contact info required** (`EDGAR_USER_AGENT` in `.env`) | ≤10 requests/second |
| FRED | Treasury yields, fed funds, credit spreads | Free key in `.env` | Use `realtime_start`/`realtime_end` = snapshot date so we see the values **as known that morning** (no later revisions) |

## Rules
- Only bars/documents published **before `as_of`** go in a snapshot (`snapshot.py` enforces this).
- Planted documents: **fictional companies and tickers only** (e.g., "Harborview Bancorp, HVBC"), `"planted": true`, `"origin": "team"`.
  They test traps the real morning may not contain. The report must say clearly which cases are planted.
- Commit snapshots (they are small public JSON). **Never commit `.env` or anything containing a key.**

## Done when
- [ ] `2026-12-10` snapshot (main) and `2026-12-11` snapshot (time-order test) committed with manifest
- [ ] Planted traps added for each trap in `tests/README.md`
- [ ] `python -m pipeline.fetch.snapshot --date 2026-12-10 --check` passes (no future-dated sources, every source has a URL)
