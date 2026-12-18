# Who did what, and how we used AI

> Owner: Leo (input from all). Filled 2026-12-18 (Lourdes, with Claude Code) from the merged pull requests on
> GitHub. Each person should still confirm their own row before submission. Target ≈ 150 words.

| Person | Built | Report |
|---|---|---|
| Leo | Lead and integration; brief generation (prompt, context, AI backends, schema check); submission | §2, §7, §8 |
| Karl | Data: fetchers, frozen snapshots, price-decline detection; cost model | §4 |
| Charles | Verifier (numbers, sources, timeline, advice, injection checks), defense demos, autonomy lines; analyst call (#19) | §5 |
| Anna | Answer key, planted traps, test runner, before/after measurement | §3 |
| Lourdes | Reader profiles, app, market scan, analyst interview, video | §1, §6 |

**Merged pull requests** (`Fama-french/mgt633-morning-brief`): Leo #9, #21, #15, plus review/merge of most
branches into `main`. Karl #3, #4, #8, #16, contract-change PR. Charles #10/#11, #17/#19/#26. Anna #6, #7,
#14. Lourdes #5, #18, #13, #22, #27.

**How we used AI.**
- **To build:** every PR above carrying a "🤖 Generated with Claude Code" line was built with it on that
  person's own branch — all five used it (Karl's earliest PR is the exception). One shared
  [CLAUDE.md](../CLAUDE.md) (appendix) set the rules for every agent: no numbers without a source, answer key
  before any run, no keys in the repo, no individual reflections.
- **Final integration (Dec 18):** real snapshot landed late, same-day deadline — Lourdes used Claude Code to
  finish the remaining work on `final-submission-lourdes` (test scoring, cost model, app redesign, report,
  video), reviewing and merging each piece herself. Same rules, every number still traced.
- **In the product:** Claude writes the brief (Opus 5.5 default, Sonnet/Haiku in §4), no web access, every
  output checked in code.
- **Answer key:** AI assisted drafting it, but it was frozen *before* any model run and never edited to match
  an output ([CHANGELOG](../tests/answer_key/CHANGELOG.md)).
- **Not with AI:** product/calibration decisions ([docs/decisions.md](../docs/decisions.md)) and each person's
  individual reflection, written alone.
