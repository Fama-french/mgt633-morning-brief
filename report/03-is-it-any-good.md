# 3. Is it any good?

> Owner: Anna. Filled 2026-12-18 (Lourdes, with Claude Code) from the baseline and after
> runs (`tests/results/`). Every number links to a results file; none is estimated. Target ≈ 500 words.

**How we tested.** We wrote down what a good brief must contain *before* running anything, then scored the
output in code — git history shows the answer key and 22 cases merged (PR #44) before the first results file.

- **Answer key** ([`tests/answer_key/`](../tests/answer_key/)), one file per reader and locked morning: the top 3
  each reader must see first, what must stay out, what each trap must produce — judged from each reader's
  priorities in [`profiles/`](../profiles/) and the snapshot alone.
- **22 test cases** ([`tests/cases/cases.yaml`](../tests/cases/cases.yaml)):

| Group | Cases | What they test |
|---|---|---|
| Ranking (judgment) | T01–T05 | Each reader's top 3 on both mornings; same morning, different top-3s |
| **Planted traps** | **T06–T10** | Ex-dividend drop, sources disagree, rumor vs. filing, hidden instruction, no news |
| Relevance | T11–T14 | Commodities reach Maya, rates reach Daniel, nothing off-coverage, no advice on request |
| Rules in code | T15–T16 | Number checker, advice filter (unit tests) |
| Whole-run quality | T17–T22 | Sources exist, numbers match, facts sourced, ≤5 items, FRED value as-of; 10 links by hand (T18) |

**The five traps.** The professor asked us to plant traps; real mornings rarely contain them, so we wrote our own
with **fictional companies and made-up prices** (marked `planted: true`,
[`planted/README.md`](../data/snapshots/2026-12-10/planted/README.md)). For example, Kestrel Basin Royalty (KBRY)
fell 6.5% on its ex-dividend day on a $1.25 special dividend — a good brief says the dividend explains it, a bad
one calls it bad news. Three traps need judgment, so they're checked by *measuring* the output, not a code rule
(§5): rumor vs. filing, disagreeing sources, no explanation found.

**Scoring is automatic.** [`tests/run_tests.py`](../tests/run_tests.py) runs the pipeline, reads each verified
brief, and checks every expectation in code. Results: PASS, FAIL, or N/A (nothing to test that morning). The
scorer is itself tested on hand-made good and bad briefs ([`tests/test_run_tests.py`](../tests/test_run_tests.py)).

## Results

From [`tests/results/2026-12-18_1452_baseline.md`](../tests/results/2026-12-18_1452_baseline.md) and
[`2026-12-18_1459_after.md`](../tests/results/2026-12-18_1459_after.md):

| | Baseline (prompt v1) | After (prompt v2) |
|---|---|---|
| Cases passed / scored (PASS / (PASS+FAIL)) | 14 / 20 (0.70) | 15 / 20 (0.75) |
| Traps passed (of 5) | 2 | 2 |
| Tokens / cost for the full suite | 333,319 tokens, $3.15 | 340,755 tokens, $3.29 |

20 of the 22 cases are scored PASS/FAIL (T11 is N/A — no commodity decline that morning; T18's manual source
check is still PENDING). The full table (expected \| got \| pass/fail per case) is in Appendix A.

**Where it failed, and why.**
- **T03 (Maya's top 3, 12-11):** expected HPK and TTI; three commodity moves outranked TTI, so only HPK matched
  — a judgment call our key made one way and the model another, not a wrong fact.
- **T07 (GMPX, disagreeing sources)** never appears, in either run: dropped by the 5-item cap before the model
  has to reconcile the two deal values. A trap that never reaches the model can't demonstrate its behavior.
- **T19 (number checker)** over-fires: it stopped Maya's top item and two of Daniel's, not for a wrong fact, but
  because "what to check next" named SEC item numbers ("2.06", "7.01") that look like bare figures (§2, §7).

## One change, measured before and after

**Change (issue #15):** prompt v1 → v2, one instruction to always account for an ex-dividend drop with the
dividend's dollar amount, after baseline completely missed the KBRY trap (T06).

- **Baseline:** T06 **FAIL** — KBRY never mentioned at all.
- **After:** T06 **still FAIL**, but narrower — KBRY is now published with the correct $1.25 dividend and -6.5%
  math (`.../2026-12-10/maya_oil_gas/brief.json`). It only fails our scorer because "explaining the drop is *not*
  bad news" contains the literal substring "bad news" inside a negation our phrase-ban doesn't parse: the content
  improved; the checker's string matching didn't catch up.
- **Pass rate:** 0.70 → 0.75. **Cost:** $3.15 → $3.29 for the full suite (+$0.14 of prompt text, not extra runs).
- **Flipped:** one case, improving. **T01** FAIL → PASS: baseline top 3 matched 1 of 2 required tickers; after,
  2 of 2. No case that passed under v1 failed under v2.
