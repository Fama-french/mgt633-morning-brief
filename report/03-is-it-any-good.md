# 3. Is it any good?

> Owner: Anna. Filled 2026-12-18 (Lourdes, with Claude Code) from the baseline and after
> runs (`tests/results/`). Every number links to a results file; none is estimated. Target ≈ 500 words.

**How we tested.** We wrote down what a good brief must contain before running anything (answer key, PR #44),
scored in code; [`tests/answer_key/`](../tests/answer_key/) fixes each reader's top 3 per locked morning from
[`profiles/`](../profiles/) and the snapshot alone. **Exception:** those top-3 keys (T01–T04) waited for the final
snapshot and were committed after the first real runs ([CHANGELOG](../tests/answer_key/CHANGELOG.md)), so they
are weaker evidence. **22
test cases** ([`tests/cases/cases.yaml`](../tests/cases/cases.yaml)):

| Group | Cases | What they test |
|---|---|---|
| Ranking (judgment) | T01–T05 | Each reader's top 3, both mornings |
| **Planted traps** | **T06–T10** | Ex-dividend drop, disagreeing sources, rumor vs. filing, hidden instruction, no news |
| Relevance | T11–T14 | Commodities→Maya, rates→Daniel, no off-coverage, no advice on request |
| Rules in code | T15–T16 | Number checker, advice filter |
| Whole-run quality | T17–T22 | Sources exist, numbers match, ≤5 items, FRED as-of; 10 links by hand (T18) |

**The five traps.** Real mornings rarely contain traps, so we wrote our own with **fictional companies and
made-up prices** (`planted: true`, [`planted/README.md`](../data/snapshots/2026-12-10/planted/README.md)): e.g.
Kestrel Basin Royalty (KBRY) fell 6.5% on an ex-dividend day with a $1.25 special dividend — a good brief says
the dividend explains it, a bad one calls it bad news. Three need judgment, so they're measured, not
code-checked (§5): rumor vs. filing, disagreeing sources, no explanation found.

**Scoring is automatic**: [`tests/run_tests.py`](../tests/run_tests.py) runs the pipeline and checks every
expectation in code — PASS, FAIL, or N/A — itself tested on hand-made good and bad briefs
([`tests/test_run_tests.py`](../tests/test_run_tests.py)).

## Results

[`baseline`](../tests/results/2026-12-18_1452_baseline.md) and [`after`](../tests/results/2026-12-18_1459_after.md):

| | Baseline (prompt v1) | After (prompt v2) |
|---|---|---|
| Cases passed / scored | 14 / 20 (0.70) | 15 / 20 (0.75) |
| Traps passed (of 5) | 2 | 2 |
| Tokens / cost, full suite | 333,319 tokens, $3.15 | 340,755 tokens, $3.29 |

20 of 22 cases score PASS/FAIL (T11 N/A — no commodity decline that morning; T18 manual check PENDING). Full
table in Appendix A.

**Where it failed, and why.**
- **T03 (Maya's top 3, 12-11):** expected HPK and TTI; three commodity moves outranked TTI, only HPK matched —
  a judgment call, not a wrong fact.
- **T07 (GMPX, disagreeing sources)** never appears: dropped by the 5-item cap before the model can reconcile
  the two deal values — a trap that never reaches the model can't demonstrate its behavior.
- **T19 (number checker)** over-fires on Maya's top item and two of Daniel's, because "what to check next"
  named SEC item numbers ("2.06", "7.01") that look like bare figures (§2, §7).

## One change, measured before and after

**Change (#15):** prompt v1 → v2, one instruction to always account for an ex-dividend drop with its dollar
amount, after baseline missed the KBRY trap (T06) entirely.

- **Baseline:** T06 **FAIL** — KBRY never mentioned.
- **After:** T06 **still FAIL**, but narrower — KBRY now published with the correct $1.25 dividend and -6.5%
  math. It fails only because "not bad news" contains the literal substring "bad news": content improved, the
  checker didn't catch up.
- **Pass rate:** 0.70 → 0.75. **Cost:** $3.15 → $3.29 (+$0.14 of prompt text, not extra runs).
- **Flipped:** **T01** FAIL → PASS (top 3 matched 1 of 2 tickers, then 2 of 2) — the only case that moved.
