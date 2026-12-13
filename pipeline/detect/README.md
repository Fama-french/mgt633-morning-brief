# pipeline/detect/: sharp-decline events (Issue #8)

**Owner:** Karl. **Feeds:** `runs/<date>/events.json` (Contract 2), which the brief prompt (`pipeline/brief/context.py`)
and the verifier (`pipeline/verify/`: numbers, sources, timeline) read. The AI never decides what counts as a drop:
the code does, before the AI sees anything.

```bash
python -m pipeline.detect.events --date 2026-12-10                 # thresholds from profiles/*.yaml
python -m pipeline.detect.events --date 2026-12-10 --daily-drop-pct -6 --relative-pct -4   # override (what-if)
python -m unittest pipeline.detect.test_events -v                  # offline, fictional tickers
```
`run_morning` calls `detect_events(snapshot)` and writes `runs/<date>/events.json`. The CLI prints the same events plus
**notes** (stderr) about every ticker it could not check and why.

Preliminary snapshots only (draft universe, possibly missing corporate actions):
```bash
python -m pipeline.detect.events --date 2026-12-10 --root data/cache/preliminary_snapshots \
    --universe data/calibration/universe_draft.yaml --allow-unadjusted
```

## Rules

| Rule | Detail |
|---|---|
| Event day | The last trading day in the snapshot: the latest bar known at `as_of` (bar complete at 16:30 ET). A ticker or benchmark without a bar that day is listed in the notes, never judged on an older move. |
| Event | `pct_change <= daily_drop_pct` **and** `pct_change - benchmark_pct <= relative_to_benchmark_pct` (both inclusive) |
| Thresholds | Per profile (`thresholds:` in `profiles/*.yaml`), so each reader's tickers use that reader's rules and first benchmark. Arguments to `detect_events` / CLI flags override every profile. A threshold set to `null` is not applied; both `null` is refused. Missing → defaults −5.0 / −3.0 |
| Split | Previous close ÷ ratio (new shares per old) for splits dated after the previous bar up to the event day, so a split-only move is **not** an event. A real drop on a split day gets `"split"` in `adjustments`. Volume history is split-adjusted too. |
| Ex-dividend | Previous close − dividend; a drop that is only the dividend is **not** an event; a larger drop gets `"ex_dividend"` in `adjustments`. |
| Benchmark | XOP / XLRE get the same split and dividend adjustments, so a benchmark ex-dividend day doesn't distort `relative_pct`. |
| `prev_close` | The **adjusted** previous close, so `close / prev_close − 1 = pct_change`. The raw close is in the `price:<T>` document. |
| `volume_ratio` | Event-day volume ÷ average of the previous 20 bars (null with fewer than 5 bars or zero volume). |
| Rounding | Percentages to 2 decimals (the verifier allows ±0.1 point); `volume_ratio` to 2 decimals (copied exactly). |
| `explain_cutoff` | 16:00 ET on the event date, with the right offset (−05:00 in winter, −04:00 in summer). |
| Missing data | A ticker without corporate actions (its own or its benchmark's) is **skipped with a note**: an unrecorded split would look like a crash. `--allow-unadjusted` lifts this for preliminary snapshots only. |

The arithmetic is the same as `data/calibration/calibrate.py::daily_moves`, which calibrates the thresholds (Issue #1):
on all cached real data (2,153 ticker-days, 14 with an adjustment) the two give the same moves (see `tests/results/`).

## Open items (team)

- **D6 thresholds are not signed.** The profiles still hold the placeholders −5.0 / −3.0. Calibration runs after the
  Dec 14 data batch. Changing them is a profile edit, with no code change.
- **Planted traps (cases 6 and 10, Anna):** a planted ticker is in no profile, so it has no benchmark or threshold and is
  listed in the notes rather than checked. `pipeline/brief/context.py` also only sends a reader the events and documents
  for that reader's tickers. The team has to decide how a planted ticker is assigned to a reader, for example a
  `planted_tickers` list per profile. That is a profile change, so it isn't made here.
- **Ex-dividend trap (case 6):** per Contract 2 the move is dividend-adjusted, so a drop equal to the dividend produces
  **no** event. For the trap to show an `ex_dividend` event, the planted drop must exceed the dividend by more than the
  threshold, or the team decides to also report such days.
