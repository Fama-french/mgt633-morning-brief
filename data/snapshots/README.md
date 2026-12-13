# data/snapshots/ — frozen mornings (Issue #4)

Each folder is one morning as the AI may see it at **06:00 ET** (Contract 1 in
[docs/architecture.md](../../docs/architecture.md)). Built by `pipeline/fetch/snapshot.py` (Karl); planted traps by Anna.
**Only final snapshots live here.** Preliminary builds go to the git-ignored `data/cache/preliminary_snapshots/`.

## Preliminary vs final

| | Preliminary | Final |
|---|---|---|
| Command | `--build [--universe <draft.yaml>]` | `--build --final --fred-rule <rule>` |
| Written to | `data/cache/preliminary_snapshots/<date>/` (git-ignored) | `data/snapshots/<date>/` (committed) |
| Universe | any YAML (e.g. `data/calibration/universe_draft.yaml`) | the signed `profiles/` only, with no `OG1`/`CRE1` placeholders |
| Gaps | allowed; listed in `manifest.notes` ("Missing: ...") | refused: every ticker and benchmark needs prices (21+ bars) and corporate actions |
| Planted traps | merged if present | required (`--allow-no-planted` for a morning without traps) |
| `manifest.notes` starts with | `PRELIMINARY:` | `FINAL:` |
| `--check` | never prints OK (it reports PRELIMINARY) | must print OK, or the build is refused and nothing here changes |

## Commands

```bash
# preliminary (today: draft universe, safer FRED rule)
python -m pipeline.fetch.snapshot --date 2026-12-10 --build --fred-rule day_before \
    --universe data/calibration/universe_draft.yaml
python -m pipeline.fetch.snapshot --date 2026-12-10 --check --preliminary

# final (only once the dependencies in "Before the final snapshots can be committed" below are met)
python -m pipeline.fetch.snapshot --date 2026-12-10 --build --final --fred-rule day_before
python -m pipeline.fetch.snapshot --date 2026-12-11 --build --final --fred-rule day_before
python -m pipeline.fetch.snapshot --date 2026-12-10 --check        # prints OK
python -m unittest pipeline.fetch.test_snapshot                     # offline, fictional data
```

The builder **never sends an Alpha Vantage request** (it reads the cache only), so it cannot touch the 25/day budget.
EDGAR and FRED go through the #3 fetchers: cache first, and anything missing is fetched once and cached.
Re-building with the same cache gives byte-identical files.

## How each part is made (time discipline)

| File | Source | Rule |
|---|---|---|
| `prices/<T>.json` | Alpha Vantage `TIME_SERIES_DAILY` (raw JSON, trimmed) | only bars whose close (16:30 ET on the bar date) is at or before `as_of`; `Last Refreshed` rewritten to the last kept bar |
| `corporate_actions/<T>.json` | Alpha Vantage `DIVIDENDS`, `SPLITS` | `{"splits": [{"date", "ratio"}], "dividends": [{"ex_date", "amount"}]}`; only actions dated before the as_of day and not declared after it; `ratio` = new shares per old share |
| `macro/<SERIES>.json` | FRED, as known on the rule's date (`--fred-rule`) | observations dated on or after the as_of day are dropped (a daily value can't be known before its day ends) |
| `sources.jsonl` | built from all of the above + EDGAR + `planted/` | one line per document, sorted by `published_at`; none after `as_of` |
| `planted/` | Anna | never modified by the builder; merged into `sources.jsonl` exactly as written |

`sources.jsonl` documents:

| source_id | type | published_at | text |
|---|---|---|---|
| `price:<T>` | price | 16:30 ET on the last bar's date | last 10 bars as `open@D:`, `high@D:`, `low@D:`, `close@D:`, `volume@D:` lines (unadjusted), plus `ex_dividend@D:` / `split@D:` from the last 30 days |
| `macro:<SERIES>` | macro | end of the FRED "known on" day (23:59:59 ET), never later than `as_of` | last 10 values as `value@D:` lines |
| `edgar:<accession>` | filing | EDGAR acceptance time, converted to ET | 8-K: item names, then the text from the first "Item x.xx" heading (cover page and inline-XBRL header removed). 10-Q/10-K: a one-line description and the filing index link (full text not included) |
| `edgar:<accession>:ex-99.1` | filing | same as its 8-K | the press release text (EX-99.x) |

Filings: 8-K, 10-Q, 10-K (and amendments) accepted in the 45 days before `as_of`; text capped at 20,000 characters
(the prompt step cuts again at 6,000). Labels use the `label@date: value` format that `pipeline/verify` reads, so a
figure can cite `price:HPK` / `close@2026-12-09`. No news: Alpha Vantage `NEWS_SENTIMENT` is premium-only on our key
(see `data/README.md`).

## What `--check` verifies

- `manifest.json` has every Contract 1 key; `as_of` has a timezone and falls on the folder's date.
- Every source has all Contract 1 fields with the right types, a non-empty unique `source_id`, an `http(s)` URL, a
  `published_at` with a timezone, and none is after `as_of`.
- Planted: `type: planted` or `origin: team` ⇒ `planted: true`; `planted: true` ⇒ `origin: team`; planted tickers are
  not in the universe and not in SEC's ticker list (from the cache); every line of `planted/sources.jsonl` is in
  `sources.jsonl`, unchanged.
- No price bar, corporate action or macro observation is dated on or after the as_of day; every universe ticker and
  benchmark has `prices/` and `corporate_actions/`; prices end at most 5 days before `as_of`.
- **Every number in a `price:` or `macro:` document equals the value in its data file** (also for planted price
  documents, so a planted `price:<T>` needs `planted/prices/<T>.json`).

## For Anna: planted/ layout

```
data/snapshots/<date>/planted/
  sources.jsonl                   Contract 1 lines: "planted": true, "origin": "team", fictional tickers, published_at with timezone
  prices/<FAKE>.json              optional: Alpha Vantage daily format, for traps that need a price move (ex-dividend drop, drop with no news)
  corporate_actions/<FAKE>.json   optional: {"splits": [...], "dividends": [{"ex_date", "amount"}]}
```

Put the folder in place, then re-run the final build: the trap data is copied into `prices/` and `corporate_actions/`
and the documents into `sources.jsonl`. A planted ticker that is real (in the universe or at the SEC) is refused.

## Before the final snapshots can be committed

The builder and checker are done and tested. **No final snapshot is committed yet**, because a final build refuses to
run until all of these hold:

| # | Dependency | Owner | Status (Dec 13) |
|---|---|---|---|
| 1 | Missing Alpha Vantage data fetched: `TIME_SERIES_DAILY` for DEC, `SPLITS` for XLRE, PUMP, ACDC, TTI, IVT, CUZ, TRTX, HTH | Karl (scheduled batch) | Scheduled for Dec 14, 15:00 ET (9 requests, within the 25/day budget). If DEC fails again, GRNT (already cached) is the fallback |
| 2 | Tickers (D5) signed and `profiles/*.yaml` updated with them (no `OG1`/`CRE1` placeholders) | Team; Karl via Issue #1 | Draft only (`data/calibration/universe_draft.yaml`, not merged) |
| 3 | Thresholds (D6) signed | Team; Karl via Issue #1 | Calibration runs after the Dec 14 batch. Doesn't block the snapshot build, but does block event detection (Issue #8) |
| 4 | FRED date rule chosen (`day_before` recommended, or `as_of_date`) | Team (Contract 1 owner) | Open. `day_before` is a Contract change to `docs/architecture.md` |
| 5 | Planted traps in `data/snapshots/<date>/planted/` (layout above) | Anna | Not received. Without them, a final build needs `--allow-no-planted` |
| 6 | News fallback approved (8-K press releases + planted docs instead of `NEWS_SENTIMENT`) | Leo | Open. Not a blocker: snapshots build without `news` documents |

Once 1, 2, 4 and 5 are done: run the two final builds and `--check` (commands above), save the check output to
`tests/results/`, and commit `data/snapshots/2026-12-10/` and `2026-12-11/` in a follow-up commit on this PR.

## Open decisions (not changed here)

- **FRED date rule** (`as_of_date` = Contract 1 as written, or `day_before`): `as_of_date` can include values published
  after 06:00 on the snapshot day; `day_before` cannot. Final builds must name the rule. See `data/README.md`.
- **News**: no `news` documents until Leo approves the fallback (8-K press releases + planted documents).
- A `status` field in `manifest.json` would be cleaner than the `PRELIMINARY:`/`FINAL:` prefix in `notes`, but it is
  a Contract change, so it is only proposed.
