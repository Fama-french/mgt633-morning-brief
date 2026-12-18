# Who did what, and how we used AI

> Owner: Leo (input from all). Filled 2026-12-18 (Lourdes, with Claude Code) from the merged pull requests on
> GitHub. Each person should still confirm their own row before submission. Target ≈ 150 words.

| Person | Built | Report |
|---|---|---|
| Leo | Lead and integration; brief generation (prompt, context, AI backends, schema check); submission | §2, §7, §8 |
| Karl | Fetchers, snapshots, event detection, ticker and threshold calibration, contract changes, cost model | §4, §7 (calibration) |
| Charles | Verifier (numbers, sources, timeline, advice, injection checks), defense demos, autonomy lines; analyst call (#19) | §5 |
| Anna | Answer key, planted traps, test runner, before/after measurement | §3 |
| Lourdes | Reader profiles, app, market scan, analyst interview, video | §1, §6 |

**Merged pull requests** (`Fama-french/mgt633-morning-brief`): Leo #9, #21, #15, plus review/merge of most
branches into `main`. Karl #3, #4, #8, #16, contract-change PR. Charles #10/#11, #17/#19/#26. Anna #6, #7,
#14. Lourdes #5, #18, #13, #22, #27.

**How we used AI.**
- **To build:** every PR above carrying a "🤖 Generated with Claude Code" line was built with it on that
  person's own branch — all five used it (Karl's earliest PR is the exception; Karl also used ChatGPT for planning and review). One shared
  [CLAUDE.md](../CLAUDE.md) (appendix) set the rules for every agent: no numbers without a source, answer key
  before any run, no keys in the repo, no individual reflections.
- **Final integration (Dec 18):** Lourdes used Claude Code to finish test scoring, costs, app, report and
  video on one branch, reviewing each piece.
- **In the product:** Claude writes the brief, with no web access; code checks every output.
- **Answer key:** frozen before any run (PR #44), except T01–T04, written with AI after the first real runs
  (§3, [CHANGELOG](../tests/answer_key/CHANGELOG.md)).
- **Not with AI:** product/calibration decisions ([docs/decisions.md](../docs/decisions.md)) and each person's
  individual reflection, written alone.
