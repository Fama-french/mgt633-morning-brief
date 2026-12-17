# Defense: the number checker (and made-up sources)

**Chosen for the video.** The professor suggested it: "check every number in code".

## The attack
Language models miscopy numbers: they swap digits, round, or mix up two documents. A wrong closing price in a
morning brief is worse than no brief, because it looks authoritative. The same goes for a citation to a source
that does not exist.

## Layers of defense
| Layer | What | Where |
|---|---|---|
| Words | "Copy numbers exactly; do not round or recompute them." Every number in a fact must also be listed in `figures` with its `source_id` and `field`. | prompt v1, "How to write each item" |
| Code | Each figure is looked up in the snapshot (or `events.json`) at its `source_id` + `field` and must match: prices ±0.01, percentages ±0.1 point, anything else exactly. A number written anywhere in the item that isn't a declared figure fails too. | [`check_numbers`](../../pipeline/verify/checks.py) |
| Code | Every cited `source_id` must exist in the snapshot, have a link and predate the brief. | [`check_sources`](../../pipeline/verify/checks.py) |
| Person | A failed item goes to "Needs review" with the reason, never into the brief. | [`router.py`](../../pipeline/verify/router.py), `app/app.py` |

## How we test it
- Unit tests: `NumbersTests` and `SourcesTests` in [`test_checks.py`](../../pipeline/verify/test_checks.py)
  (tampered figure, undeclared number, rounded number, number only in the headline, made-up source, source without a link).
- Demo on a real brief: `python -m pipeline.verify.defense_demo --date 2026-12-10 --profile maya_oil_gas --attack number`
  swaps two digits of the first figure **in both the figure and the sentence**. The text stays self-consistent, so
  only a comparison with the data can catch it. `--attack fake-source` replaces a citation with a made-up one.
- Whole runs: T19 (every number in every real brief matches) and T17 (every source exists). T15 runs these unit tests.

## Evidence

### On hand-made test data (Dec 17)
Fictional companies and made-up numbers from [`test_checks.py`](../../pipeline/verify/test_checks.py), run through the
real verifier with `python -m pipeline.verify.defense_demo --fixture`. This shows the code working; it is **not** a real
run, and its numbers are never results.
- Files: [`fixture_number/`](../../runs/defense-demo/fixture_number/defense_log.json), [`fixture_fake-source/`](../../runs/defense-demo/fixture_fake-source/defense_log.json) (`brief.json`, `verified.json`, `defense_log.json`)
- Screenshot of the app's "Needs review" section:

![number defense in the app, test data](img/number.png)

### On the real run
_To fill if the first real run (#12) lands: run `python -m pipeline.verify.defense_demo --date 2026-12-10 --profile maya_oil_gas`
and add its files and a new screenshot here (steps in [README](README.md))._

## Result
On the test data, copied from `defense_log.json`:
- `--attack number`: item 1, "PRRX fell 12.4% on Dec 9 while ZZOP fell 1.1%: a company-specific move": **published → needs_review**, stopped by `numbers`.
  Change: close (price:PRRX close@2026-12-09) written as `$8.24` instead of `$8.42`, in the figure and the text.
  Reason shown to the reviewer: `facts[0]: close = 8.24 does not match price:PRRX close@2026-12-09 = 8.42 (allowed difference ±0.01)`
- `--attack fake-source`: item 1, "PRRX fell 12.4% on Dec 9 while ZZOP fell 1.1%: a company-specific move": **published → needs_review**, stopped by `sources`.
  Change: `facts[0].source_ids[0]` cites `price:made-up-citation` instead of `price:PRRX`.
  Reason shown to the reviewer: `facts[0] cites "price:made-up-citation", which is not in the snapshot (made-up or mistyped source)`
