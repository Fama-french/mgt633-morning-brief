# Issue #1: final proposal for sign-off (D5 universe, D6 thresholds, FRED date rule)

Karl, 2026-12-17. To post in issue #1. **Not signed yet.** Every number below comes from a file in
`data/calibration/results/` (calibration run 2026-12-14 15:06 ET, all 48 Alpha Vantage items cached, 0 missing),
or from a final-mode rehearsal build of both snapshots on 2026-12-17 (a scratch copy, nothing committed).
Calibration uses exactly the Issue #8 detection rule (split-adjusted; ex-dividend flagged, not subtracted),
checked at 0 differences on 2,250 ticker-days (`python -m data.calibration.check_parity`).

Calibration window: 97 trading days, 2026-07-24 .. 2026-12-09 (the last close before the first locked morning).
Target: 0.5–2 alerts per trading day per reader.

## 1. Universe (D5): unchanged from the profiles already on main

| Reader | Tickers | Benchmark | Indicators (FRED) |
|---|---|---|---|
| Maya | HPK, REPX, VTS, WTI, SD, BKV, DEC, PUMP, ACDC, TTI | XOP | DCOILWTICO, DCOILBRENTEU, DHHNGSP, DGS10 |
| Daniel | IVT, CUZ, TRTX, HTH | XLRE | DGS10, BAMLC0A0CM, FEDFUNDS |

The two "pending price check" names now pass: DEC and TRTX have full price and corporate-action data, and both
final snapshots build with every ticker complete (`--final` refuses any gap). Planted test tickers
(KBRY, GMPX, CPLD, BWWS, RFHO) stay as `test_tickers` (Leo, #47) and are never fetched.

## 2. Stock thresholds (D6)

Rule: an event when the day's move ≤ `daily_drop_pct` **and** the move minus the benchmark's ≤ `relative_to_benchmark_pct`.

| Reader | Proposed | Events in 97 days | Per day | Per month | Days with no alert | In target? | Events by ticker |
|---|---|---|---|---|---|---|---|
| **Maya** | **−5% / −3 pp** | 63 | 0.649 | 13.6 | 64% | yes | ACDC 16, PUMP 10, TTI 10, HPK 9, BKV 7, WTI 6, REPX 4, VTS 1 |
| Maya (alternative) | −4% / −3 pp | 82 | 0.845 | 17.8 | 56% | yes | |
| **Daniel** | **−3% / −2 pp** | 8 | 0.082 | 1.7 | 92% | no (below) | TRTX 6, CUZ 2 |
| Daniel (now in profile) | −4% / −3 pp | 1 | 0.010 | 0.2 | 99% | no | TRTX 1 |

- **Maya −5/−3** is in the target band and is what the profile already holds, so her profile doesn't change.
  Check on the final data: the 60-trading-day backtest to 2026-12-10 gives 39 events (0.65 a day), the same rate.
- **Daniel −3/−2** is the most sensitive pair we tested. No pair reaches 0.5 a day: CRE names rarely fall 3% in a
  day. This is a finding, not a defect: Daniel's brief rests mainly on filings and rates, and price drops are rare
  events for him. Changing his profile from −4/−3 to −3/−2 means 8 alerts instead of 1 over 97 days.
- **Effect on the locked mornings: none.** On the rehearsal snapshots the events are the same under both
  Daniel settings (no Daniel event on either morning):
  - 12-10: RFHO −11.08% (planted), KBRY −6.50% flagged `ex_dividend` (planted), TTI −5.15% (−5.34 pp vs XOP)
  - 12-11: HPK −6.56% (−4.71 pp), TTI −5.43% (−3.59 pp)

## 3. Commodity threshold (D3, commodity part)

| Series | −5% events, long window (all FRED history cached) | Per month | −5% events, 97-day window |
|---|---|---|---|
| WTI (DCOILWTICO) | 42 of 1,253 days | 0.7 | 6 |
| Brent (DCOILBRENTEU) | 41 of 1,268 days | 0.7 | 10 |
| Henry Hub (DHHNGSP) | 218 of 1,253 days | 3.7 | 11 |

- **Proposed: −5% for all three.** Maya's stocks (−5/−3) plus commodities (−5%) together give 0.928 alerts a day
  over the 97 days (in band, `maya_combined_grid.csv`).
- **Proposed: commodity events stay OFF in the class build.** Turning them on needs a Contract 2 change (null
  benchmark fields) and a `context.py` change (Leo's). Also, under the FRED rule below, the newest commodity price
  known at 06:00 on Dec 10 and Dec 11 is from **Dec 8**, so a commodity "event" would be two days stale.
  Commodity prices still reach Maya's brief as `macro:` sources. The report states this as a limit (§7).
  The detector already supports it (`--commodities`, `commodity_drop_pct`) for next month.
- **Leaving them off changes nothing on our two mornings.** With commodity detection switched on, the final
  snapshots give **0 commodity events** on 12-10 and 12-11, even at −2%: the latest prices known (Dec 7 → Dec 8)
  all rose (WTI 83.58 → 84.21, Brent 95.19 → 101.36, Henry Hub 2.54 → 3.09). Issue #8's commodity criterion
  ("same logic for WTI / Brent / Henry Hub") is met in code and tests (3,774 series-days, 0 differences with the
  calibration); it is just not switched on.

## 4. FRED date rule: `day_before` (recommended)

A series is taken **as known at the end of the day before the morning** (Dec 9 for the 12-10 snapshot, Dec 10 for
12-11). The alternative, `as_of_date`, could include values published after 06:00 on the snapshot day, which is
look-ahead. `day_before` can't. This adds one note to Contract 1 in `docs/architecture.md` (in the #4 PR).

## 5. What I need

| Who | Decision |
|---|---|
| Team (2 thumbs up are enough tonight) | D5 universe as above; D6 Maya −5/−3, Daniel −3/−2; commodities −5%, off in the class build; FRED `day_before` |
| Leo (Contract 1 owner) | OK for the `day_before` note in `docs/architecture.md`, and for the news fallback the snapshots already use (8-K press releases + planted documents; Alpha Vantage news is premium-only) |
| Lourdes (profiles owner) | OK for me to change Daniel's thresholds to −3/−2 in `profiles/daniel_cre_credit.yaml` and drop the "pending validation" comments |
| Anna | Confirm 12-11 has no planted traps (all 5 are on 12-10), so the 12-11 snapshot is built with `--allow-no-planted` |
