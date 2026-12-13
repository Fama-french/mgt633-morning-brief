# pipeline/detect/: sharp-decline events (Issue #8)

**Owner:** Karl. **Feeds:** `runs/<date>/events.json` (Contract 2), which the brief prompt (`pipeline/brief/context.py`)
and the verifier (`pipeline/verify/`: numbers, sources, timeline) read. The AI never decides what counts as a drop:
the code does, before the AI sees anything.

```bash
python -m pipeline.detect.events --date 2026-12-10                 # thresholds from profiles/*.yaml
python -m pipeline.detect.events --date 2026-12-10 --daily-drop-pct -6 --relative-pct -4   # override (what-if)
python -m pipeline.detect.events --date 2026-12-10 --backtest      # events per threshold, last 60 trading days (D6)
python -m pipeline.detect.events --date 2026-12-10 --commodities   # + WTI / Brent / Henry Hub (pending, see below)
python -m unittest pipeline.detect.test_events -v                  # offline, fictional tickers, hand-made series
```
`run_morning` calls `detect_events(snapshot)` and writes `runs/<date>/events.json`. The CLI prints the same events plus
**notes** (stderr) about every ticker it could not check and why.

Preliminary snapshots only (draft universe, possibly missing corporate actions):
```bash
python -m pipeline.detect.events --date 2026-12-10 --root data/cache/preliminary_snapshots \
    --universe data/calibration/universe_draft.yaml --allow-unadjusted
```

## Stocks

| Rule | Detail |
|---|---|
| Event day | The last trading day in the snapshot: the latest bar known at `as_of` (bar complete at 16:30 ET). A ticker or benchmark without a bar that day is listed in the notes, never judged on an older move. |
| Event | `pct_change <= daily_drop_pct` **and** `pct_change - benchmark_pct <= relative_to_benchmark_pct` (both inclusive). Benchmark: the reader's first benchmark (XOP for oil & gas, XLRE for CRE). |
| Thresholds | Per profile (`thresholds:` in `profiles/*.yaml`), so each reader's tickers use that reader's rules. Arguments to `detect_events` / CLI flags override every profile. A threshold set to `null` is not applied; both `null` is refused. Missing → defaults −5.0 / −3.0 |
| Split | Previous close ÷ ratio (new shares per old) for splits after the previous bar up to the event day, so a **split-only move is suppressed** and never shows up as a crash. A real drop on a split day gets `"split"` in `adjustments`. Volume history is split-adjusted too. |
| Ex-dividend | The drop is measured as traded and **flagged** with `"ex_dividend"` in `adjustments`, never suppressed, so the brief can say the dividend explains (part of) it. This is the ex-dividend trap. The dividend amount is in the `price:<T>` document (`ex_dividend@D:` line). |
| Benchmark | Split-adjusted the same way. |
| `prev_close` | The split-adjusted previous close, so `close / prev_close − 1 = pct_change`. |
| `volume_ratio` | Event-day volume ÷ average of the previous 20 bars (null with fewer than 5 bars or zero volume). |
| Rounding | Percentages to 2 decimals (the verifier allows ±0.1 point); `volume_ratio` to 2 decimals (copied exactly). |
| `explain_cutoff` | 16:00 ET on the event date, with the right offset (−05:00 in winter, −04:00 in summer). |
| Missing data | A ticker without corporate actions (its own or its benchmark's) is **skipped with a note**: an unrecorded split would look like a crash. `--allow-unadjusted` lifts this for preliminary snapshots only. |

## Commodities (WTI, Brent, Henry Hub): built, off by default

Same rule on FRED's latest observation known at `as_of` vs the previous one: `pct_change <= commodity_drop_pct`
(optional key in a profile's `thresholds:`, default −5.0). FRED's missing values (`.`) are skipped.
- `ticker` is the FRED series id (`DCOILWTICO`, `DCOILBRENTEU`, `DHHNGSP`), never `WTI`: W&T Offshore (`WTI`) is a stock
  in the draft universe, so a commodity event called `drop:WTI:...` would collide with it. The `macro:<series>`
  document holds the same values, so the brief can cite them.
- A series is checked if a profile lists it in `indicators` (Maya does, Daniel doesn't).
- There is no benchmark, so `benchmark`, `benchmark_pct` and `relative_pct` are `null`. Contract 2 types them as
  non-null, so commodity events stay **off** (`commodities=False`) until that Contract change is approved.

## Backtest (threshold proposal, D6)

`--backtest` replays the exact detection rule on every trading day of the last 60 in the snapshot (only data known at
`as_of`) and counts events per profile for a grid of thresholds, plus commodity events. This gives the "how many events
it would have flagged recently" table for the threshold proposal in Issue #1. Run it on the final snapshot once the
Dec 14 data is in. Earlier runs miss DEC and the split histories.

The arithmetic matches `data/calibration/calibrate.py` on all cached real data (see `tests/results/`): stocks are
identical on days without a dividend, ex-dividend days equal the raw move (flagged, not subtracted), and commodity moves
are identical.

## Open items (team)

- **D6 thresholds are not signed.** The profiles still hold the placeholders −5.0 / −3.0, with no `commodity_drop_pct`.
  Changing them is a profile edit, with no code change.
- **Commodity events need a Contract 2 change** (null benchmark fields). `context.py` would also need to match a
  commodity event's series id against the reader's `indicators`. Today it matches only tickers, benchmarks and
  commodity names.
- **Planted traps (cases 6 and 10):** a planted ticker is in no profile, so it has no benchmark or threshold and is
  listed in the notes rather than checked. `context.py` also only sends a reader events and documents for that reader's
  tickers. The team has to decide how a planted ticker is assigned to a reader (a profile change, not made here).
