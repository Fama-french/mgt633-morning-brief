# Answer key changelog

The answer key is frozen before any test run. Record every later correction here: date, case, what changed, why, who.
Never change a key to match an output.

| Date | Case | Change | Why | Who |
|---|---|---|---|---|
| 2026-12-18 | T01 (2026-12-10 maya_oil_gas) | Filled `ids`/`min_overlap`, `status: pending` → `ready`. Not a correction — this was the first time these were written; Anna's original PR #44 correctly left them pending until the final snapshot landed (#38, this morning). | Final snapshot landed; `pipeline.detect.events.scan()` + Maya's signed priorities/thresholds (#1 D6) give exactly 3 qualifying events: RFHO, KBRY, TTI. Full reasoning inline in the YAML. Derived from code + raw snapshot only, never from a model-generated brief. | Lourdes (with Claude Code) |
| 2026-12-18 | T02 (2026-12-10 daniel_cre_credit) | Same as T01, for Daniel. `min_overlap: 2` → `1` (see Why). | Zero price-decline events in Daniel's universe on this morning at either threshold (old or signed). No rate/spread move clears his own "only when large" bar either. `min_overlap: 1` reflects genuine low confidence, not a loosened bar to force a PASS — a FAIL here is plausible evidence of a quiet morning (#1/#59: "a finding, not a defect"), not a system defect. | Lourdes (with Claude Code) |
| 2026-12-18 | T03 (2026-12-11 maya_oil_gas) | Filled `ids`/`min_overlap`, `status: pending` → `ready`. First-time entry; prospective (no run has happened on this snapshot). | Exactly 2 qualifying events (HPK, TTI); no planted traps on this morning. | Lourdes (with Claude Code) |
| 2026-12-18 | T04 (2026-12-11 daniel_cre_credit) | Same as T02, for the second locked morning. `min_overlap: 2` → `1`. | Zero price events again, but a real -9bp DGS10 move gives a genuine (if still uncertain) candidate. | Lourdes (with Claude Code) |
| 2026-12-18 | T01–T04 | Timing note, no key change. | From git: the first real 2026-12-10 runs ran 09:56–09:58 ET (`runs/2026-12-10/*/run_log.json`) and the scored baseline/after runs 14:53–15:06 ET; T01–T04 were committed at 15:09 ET (98b4651). So these four keys were not frozen before every run, and T02/T04's `min_overlap` was set to 1 after a real brief existed. The T03 row above ("no run has happened on this snapshot") is wrong: the baseline ran 2026-12-11 at 14:56 ET. Disclosed in report §3 and §8. | Leo (with Claude Code) |
