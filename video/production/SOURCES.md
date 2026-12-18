# Sourcing for every claim in `script.py`

Checked line-by-line against the real files below before narration was recorded. None of these numbers
were retyped from memory.

## Scene 1 — The problem
- "30 to 45 minutes a day... 90 minutes in earnings season" — [`docs/research/analyst-interviews.md`](../../docs/research/analyst-interviews.md) line 25 (analyst's own words).
- "Bloomberg costs about $32,000 a year" — [`docs/research/existing-products.md`](../../docs/research/existing-products.md) line 13 (third-party pricing, cited there).

## Scene 2 — How it works
- Six-step pipeline description — [`docs/architecture.md`](../../docs/architecture.md), [`CLAUDE.md`](../../CLAUDE.md) §3.

## Scene 3 — The signature moment
- Brent 95.19 → 101.36, Daniel's DGS10/credit-spread story — the real run, [`runs/2026-12-10/maya_oil_gas/verified.json`](../../runs/2026-12-10/maya_oil_gas/verified.json) and [`runs/2026-12-10/daniel_cre_credit/verified.json`](../../runs/2026-12-10/daniel_cre_credit/verified.json).

## Scene 4 — Trust and safety
- The 95.19 → 95.91 swap and the resulting published → needs_review flip — [`runs/defense-demo/2026-12-10_maya_oil_gas_number/defense_log.json`](../../runs/defense-demo/2026-12-10_maya_oil_gas_number/defense_log.json), a real-run-based defense demo (see commit `50991a8`).

## Scene 5 — A real failure, measured
- KBRY ex-dividend case (T06): baseline had no KBRY item; after-run says "KBRY fell -6.5% on its ex-dividend day; the $1.25 special dividend..." — [`tests/results/2026-12-18_1452_baseline.md`](../../tests/results/2026-12-18_1452_baseline.md) and [`tests/results/2026-12-18_1459_after.md`](../../tests/results/2026-12-18_1459_after.md), row T06. Note: T06 still scores FAIL after the fix, only because the brief's own negated phrase "not bad news" contains the literal banned substring "bad news" — a scorer limitation, not a content error (see report §3). The narration says the content was correctly reported, not that the test passed.
- "Same 22 test cases before and after" — both result files above, 22 rows each.

## Scene 6 — Economics
- "$0.49 per brief" — [`costs/tables/cost_per_brief.md`](../../costs/tables/cost_per_brief.md), mean list price, v1, $0.4886.
- "16 cents per correct answer" — [`costs/tables/cost_per_correct_answer.md`](../../costs/tables/cost_per_correct_answer.md), $0.1621-0.1638.
- "$49 for 100 briefs/month, ~$4,900 for 10,000" — [`costs/tables/scale.md`](../../costs/tables/scale.md), $48.77 and $4,876.61.
- "~450 analysts" — scale.md's own math: 10,000 ÷ 22 mornings/month ≈ 455.
- "over $1,000/month in salary time" — [`costs/tables/vs_today.md`](../../costs/tables/vs_today.md): $1,320-$1,980/month labor range (30-45 min × $120/h × 22 mornings), both over $1,000; terminal seat ($2,500/mo) deliberately left out of this specific comparison since Morning Brief doesn't replace it.

## Scene 7 — Limits and conclusion
- "4/5 for structure... ranking by portfolio exposure, competitor news, changes versus consensus" — [`docs/research/sample-rating.md`](../../docs/research/sample-rating.md) line 20.
- Debate tie-in — class Session 8 motion ("AI will make most people worse at thinking for themselves"), referenced in [`report/06-beyond-the-user.md`](../../report/06-beyond-the-user.md).
