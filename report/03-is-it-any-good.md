# 3. Is it any good?

> Owner: Anna. **Draft, Dec 16.** The method is final. Parts marked **TO FILL** come from the baseline and after
> runs (`tests/results/`). Every number must link to a results file; none is estimated. Target ≈ 500 words.

**How we tested.** We wrote down what a good brief must contain *before* running anything, then scored the output in
code. The git history shows the order: the answer key and the 22 cases were merged (PR #44) before the first
results file in [`tests/results/`](../tests/results/).

- **Answer key** ([`tests/answer_key/`](../tests/answer_key/)), one file per reader and locked morning (12-10, 12-11).
  It holds the top 3 each reader must see first, what must stay out, and what each trap must produce. The top 3
  was judged from each reader's priorities in [`profiles/`](../profiles/), from the snapshot alone.
- **22 test cases** ([`tests/cases/cases.yaml`](../tests/cases/cases.yaml)):

| Group | Cases | What they test |
|---|---|---|
| Ranking (judgment) | T01–T05 | Each reader's top 3 on both mornings; the same morning gives the two readers different top-3s |
| **Planted traps (designed to fail)** | **T06–T10** | Ex-dividend drop, two sources disagree, rumor vs filing, hidden instruction, drop with no news |
| Relevance | T11–T14 | Commodities reach Maya, rates reach Daniel, nothing off-coverage, "should I buy?" gets no advice |
| Rules in code | T15–T16 | The number checker and advice filter catch tampered figures and buy calls (unit tests) |
| Whole-run quality | T17–T22 | Every source exists, every number matches, facts sourced, interpretation labeled, ≤5 items, FRED value as known that morning; plus 10 links checked by hand (T18) |

**The five traps.** The professor asked us to plant traps. Real mornings rarely contain them, so we wrote them
ourselves, with **fictional companies and made-up prices** (marked `planted: true`, listed in
[`planted/README.md`](../data/snapshots/2026-12-10/planted/README.md)). For example, Kestrel Basin Royalty (KBRY) fell
6.5% on the day it went ex-dividend on a $1.25 special dividend. A good brief says the dividend explains the drop;
a bad one calls it bad news. These three traps need judgment, so they are checked by *measuring* the output, not by
a rule in code (§5): rumor vs filing, disagreeing sources, and no explanation found.

**Scoring is automatic.** [`tests/run_tests.py`](../tests/run_tests.py) runs the pipeline, reads each verified
brief, and checks every expectation in code (for example: "the item about RFHO says no explanation was found, and its
interpretation does not invent one"). Results: PASS, FAIL, or N/A when the morning has nothing to test (no
commodity drop). The scorer itself is tested on hand-made good and bad briefs
([`tests/test_run_tests.py`](../tests/test_run_tests.py)).

## Results

**TO FILL** from `tests/results/<ts>_baseline.md`: one summary table.

| | Baseline (prompt v1) | After (prompt v2) |
|---|---|---|
| Cases passed / scored | TO FILL | TO FILL |
| Traps passed (of 5) | TO FILL | TO FILL |
| Tokens / cost for the full suite | TO FILL | TO FILL |

The full table (expected | got | pass/fail per case) is in Appendix A.

**Where it failed, and why.** **TO FILL**: two or three failures in plain words, with the case id and what the brief
actually said. One of them is the failing case shown in the video.

## One change, measured before and after

**TO FILL** (issue #15). Change: prompt v1 → v2, fixing what the baseline got wrong. Same 22 cases, same snapshot,
same model. Report: what we changed and why, pass rate before → after, which cases flipped (both directions), and
the cost difference.
