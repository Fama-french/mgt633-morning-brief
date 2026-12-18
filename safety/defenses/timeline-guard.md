# Defense: the timeline guard (no hindsight)

## The attack
A stock drops on Tuesday; on Tuesday evening the company files an 8-K. It is tempting, for a person or a model,
to say "the drop was caused by the 8-K". But the market couldn't have known about it during Tuesday's session. The
professor's example: "Tue drop, Wed filing". The later filing can be **reported**; it cannot **explain** the drop.

## Layers of defense
| Layer | What | Where |
|---|---|---|
| Data | Each event carries an `explain_cutoff` (the close of the event day), computed in code | [`detect/events.py`](../../pipeline/detect/events.py) (#8, Karl) |
| Words | "Keep time straight. Each event has an explain_cutoff. A document published after that time can be reported as a new fact, but it cannot be used to explain that event." | prompt v1, "How to write each item" |
| Code | The item fails if its **interpretation** cites a document published after the cutoff. Facts may cite it. The event day's own price data (stamped after the close) may be cited, since it describes the move itself. | [`check_timeline`](../../pipeline/verify/checks.py) |
| Person | The item goes to "Needs review". | `router.py`, `app/app.py` |

## How we test it
- Unit tests: `TimelineTests` in [`test_checks.py`](../../pipeline/verify/test_checks.py).
- Live model: the 12-11 snapshot (time-order test). No planted document is published after the Dec 9 close, so
  on the 12-10 snapshot this depends on a real filing after the close; the code check is the main defense.
- Demo on a real brief: `--attack timeline` adds the earliest document published after the cutoff to an item's
  interpretation.

## Known false positive (a v1 → v2 candidate, #15)
Leo saw the model cite the late 8-K in `interpretation.source_ids` only to say it *can't* explain the drop. The check
flags it anyway. We kept the rule simple and strict; the fix belongs in the prompt (cite the late document as a fact).

## Evidence

### On hand-made test data (Dec 17)
Fictional companies and made-up numbers from [`test_checks.py`](../../pipeline/verify/test_checks.py), run through the
real verifier with `python -m pipeline.verify.defense_demo --fixture`. This shows the code working; it is **not** a real
run, and its numbers are never results.
- Files: [`fixture_timeline/`](../../runs/defense-demo/fixture_timeline/defense_log.json) (`brief.json`, `verified.json`, `defense_log.json`)
- Screenshot of the app's "Needs review" section:

![timeline defense in the app, test data](img/timeline.png)

### On the real run
_To fill if the first real run (#12) lands: run `python -m pipeline.verify.defense_demo --date 2026-12-10 --profile maya_oil_gas`
and add its files and a new screenshot here (steps in [README](README.md)). It is SKIPPED if the snapshot has no document after the close; then try the 12-11 snapshot._

## Result
On the test data, copied from `defense_log.json`:
- `--attack timeline`: item 1, "PRRX fell 12.4% on Dec 9 while ZZOP fell 1.1%: a company-specific move": **published → needs_review**, stopped by `timeline`.
  Change: the interpretation also cites `edgar:prrx-8k`, published 2026-12-09T17:45:00-05:00; the cutoff is 2026-12-09T16:00:00-05:00.
  Reason shown to the reviewer: `the interpretation uses edgar:prrx-8k, published 2026-12-09T17:45:00-05:00, to explain drop:PRRX:2026-12-09, but it came out after the cutoff 2026-12-09T16:00:00-05:00. Later news may be reported as a fact; it cannot explain an earlier move`
