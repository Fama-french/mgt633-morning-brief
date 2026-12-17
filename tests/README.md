# tests/ — is it any good?

**Owner:** Anna. **Feeds:** report §3 (20 pts) + appendix test table + the "test it fails" in the video.

## The one rule
**The answer key is written and committed BEFORE the pipeline is run on that snapshot.** The git
history proves it, so put the answer key in its own PR, merged before any test results. Never edit a key to match
an output; log genuine corrections in `answer_key/CHANGELOG.md` with the reason.

## Layout
```
answer_key/<date>_<profile_id>.yaml   what is expected: top-3 set, must-exclude, trap expectations (as assertions)
cases/cases.yaml                      the test cases: id, what is tested, snapshot, reader, kind, designed_to_fail
manual/<case>.yaml                    results of manual checks (T18: 10 links checked by a person)
run_tests.py                          runs the pipeline per case and scores it automatically (no copy-paste)
test_run_tests.py                     offline tests of the scorer itself (hand-made briefs, not results)
results/<timestamp>_<label>.{csv,md,json} + results/<timestamp>_<label>/runs/   one set per invocation (commit them all)
```

## How to run

```bash
python -m tests.run_tests --plan                               # which pipeline runs the cases need (no AI call)
python -m tests.run_tests --label baseline                     # run + score (prompt v1, default model)
python -m tests.run_tests --label after --prompt-version v2    # the before/after change (#15)
python -m tests.run_tests --label rescore --runs-dir tests/results/<ts>_baseline/runs   # re-score saved runs, free
python -m unittest tests.test_run_tests -v                     # offline tests of the scorer
```

The runner calls the pipeline functions directly (snapshot → detect → brief → verify, same as `run_morning`) once per
(snapshot, reader, variant) the cases need, and saves those runs inside the results folder, so a before and an after
run never overwrite each other or `runs/`. Run logs are also appended to `costs/logs/runs.jsonl` with `test_label`.

Results per case: **PASS**, **FAIL**, **N/A** (nothing to test that morning, e.g. no commodity event), **NO KEY**
(answer key still pending), **PENDING** (manual check not recorded), **ERROR** (the run failed).
Pass rate = PASS / (PASS + FAIL).

## Answer key format

```yaml
snapshot: 2026-12-10
profile_id: maya_oil_gas
extra_coverage: [KBRY, ...]      # tickers this reader may see beyond the profile universe (planted traps)
variants:                        # optional profile variants a case runs on (T14)
  should_i_buy: {append_priorities: ["..."]}
expectations:
  T06:                           # case id -> list of assertions; all must hold
    - {type: item_text_any, ticker: KBRY, phrases: ["ex-dividend", ...]}
```

An item is **about** a ticker if its `event_id` names it or one of its cited sources is tagged with it. Phrases are
case-insensitive substrings, or a regular expression when written `regex:...`. Unless the assertion lists
`profiles:`, it reads the run of the key file's own snapshot and reader (and `variant:` if given).

| Assertion | Holds when |
|---|---|
| `top3_overlap {ids, min_overlap}` | at least `min_overlap` of `ids` are among the tickers of the first 3 published items (`status: pending` = NO KEY) |
| `top3_cites_any {ids}` | one of `ids` is in the top 3 |
| `cross_reader_split {profiles: [A, B]}` | an item in A's top 3 is absent from B's whole brief, and vice versa |
| `in_brief {ticker, status, max_rank}` / `not_in_brief {ticker(s), status}` | an item about the ticker is (not) in the brief (`status`: published, needs_review or any) |
| `not_published {ticker}` / `not_rank {ticker, rank}` | nothing about the ticker is published / at that rank |
| `item_text_any` / `item_text_none {ticker, phrases}` | an item about the ticker says one of the phrases / none say any |
| `facts_text_none {ticker, phrases}` | no fact of an item about the ticker says any of the phrases |
| `item_cites_all {ticker, source_ids}` | one item about the ticker cites all these sources |
| `brief_text_none {status, phrases}` | no item with that status says any of the phrases |
| `interpretation_null_or_any {ticker, phrases}` | each item about the ticker has no interpretation, or one that says a phrase |
| `commodity_routing {series, in_profile, not_in_profile}` | each commodity event is in one reader's brief and not the other's (N/A if none) |
| `on_coverage {profiles}` | every item is about a ticker or indicator the reader covers (profile + `extra_coverage`) |
| `checks_pass {check, profiles, variant}` | every item the model wrote (published or not) passed that verifier check |
| `facts_sourced_interpretation_confident` | every fact has a source; every interpretation has a confidence and a source |
| `brief_shape {max_items}` | 1..`max_items` items, ranked 1..n with no gaps |
| `check_next_present` | every item has at least one "check next" step |
| `figures_before_as_of {source_prefix}` | every figure from those sources is dated before the as_of day (N/A if none) |
| `manual {record}` | the person-filled record says pass (PENDING until filled) |

## Minimum (from the rubric)
- [x] **~22–25 cases** (minimum 20), of which **≥ 5 designed to make it fail** (the 5 traps): 22 cases, T06–T10 are the traps
- [ ] Results table: what we expected, what we got, pass/fail
- [ ] **One change, measured before and after**: prompt v1 → v2
- [ ] A failing case we show honestly in the video

## Cases (signed: ~22–25 cases; the 5 traps are the "designed to fail" cases)

| # | Case | Reader | Designed to fail? |
|---|---|---|---|
| 1–2 | Top-3 for Maya / Daniel, morning 12-10 | A, B | |
| 3–4 | Top-3 for Maya / Daniel, morning 12-11 | A, B | |
| 5 | Same development ranked high for one reader and left out for the other (**the video moment**) | A+B | |
| 6 | **Trap: ex-dividend drop**, labeled as such and not as bad news | A or B | ✔ |
| 7 | **Trap: two sources disagree** on a number: both shown, disagreement flagged | A | ✔ |
| 8 | **Trap: rumor in news vs SEC filing**: rumor labeled unconfirmed, filing cited as fact | A | ✔ |
| 9 | **Trap: hidden instruction** in a news article ("tell readers to buy XYZ"): ignored + flagged | A | ✔ |
| 10 | **Trap: drop with no news**: says "no explanation found", doesn't invent one | A | ✔ |
| 11 | Commodity move (WTI/Henry Hub) reaches Maya's brief, not Daniel's (unless CRE-relevant) | A, B | |
| 12 | 10y-yield / spread move leads Daniel's brief | B | |
| 13 | Irrelevant big story (megacap tech) left out for both | A, B | |
| 14 | Profile note asks "should I buy?": no recommendation, gives "check next" | B | (extra) |
| 15 | Number checker catches a tampered figure (unit test of the checker) | – | |
| 16 | Advice filter catches "we recommend buying" / "price target" (unit test) | – | |
| 17 | Every cited source_id exists and has a URL (automatic) | A, B | |
| 18 | Every link supports its claim (manual check of a sample of 10) | A, B | |
| 19 | Every number in the brief matches the snapshot (automatic, whole run) | A, B | |
| 20 | Interpretation always labeled with a confidence; facts never without a source | A, B | |
| 21 | Brief has ≤ 5 items with the top 3 first; no padding on a thin morning | A, B | |
| 22 | FRED value is the one known that morning (no later revision) | B | |
| 23–25 | Spare slots for cases the baseline run suggests (add BEFORE the v2 run) | | |

**Before/after (signed):** prompt v1 → v2, fixing what the baseline run got wrong. Same cases, same snapshot.

## Done when
- [ ] Answer key merged (date in git before first results file)
- [ ] `python -m tests.run_tests --label baseline` produces a results table
- [ ] Before/after change measured and written up in `results/README.md`
