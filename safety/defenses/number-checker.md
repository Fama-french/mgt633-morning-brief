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
_To fill after the real run (see [README](README.md)). Do not use fixture numbers._
- Real brief: `runs/2026-12-10/maya_oil_gas/brief.json`
- Attacked brief and verifier output: `runs/defense-demo/2026-12-10_maya_oil_gas_number/` (`defense_log.json`)
- Screenshot: `img/number.png`

## Result
_To fill: copy `status_before`, `status_after` and the `numbers` detail from `defense_log.json`._
