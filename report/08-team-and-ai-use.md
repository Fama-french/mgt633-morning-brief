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

**Merged pull requests** (GitHub, `Fama-french/mgt633-morning-brief`): Leo #9, #21, #15, plus review/merge of most
branches into `main`. Karl #3, #4, #8, #16, and the 12-17 contract-change PR. Charles #10/#11, #17/#19/#26. Anna
#6, #7, #14. Lourdes #5, #18, #13, #22, #27.

**How we used AI.**
- **To build:** every PR above carrying a "🤖 Generated with Claude Code" line was built with it on that person's
  own branch — Leo, Karl, Charles, Anna and Lourdes all used it (Karl's earliest PR, #3/#36, is the one
  exception). One shared [CLAUDE.md](../CLAUDE.md) (in the appendix) set the rules for every agent: no numbers
  without a source file, the answer key written before any run, no keys in the repo, no individual reflections.
- **In the product:** Claude writes the brief (Opus 5.5 default; Sonnet/Haiku compared in §4), no web access,
  every output checked in code.
- **Answer key:** Anna's PR (#44) carries the same line, so AI assisted drafting it — but it was still frozen
  *before* any model run on the final snapshot, and never edited to match an output
  ([CHANGELOG](../tests/answer_key/CHANGELOG.md)). Drafting a document isn't the same as choosing the answer from
  the data it tests.
- **Not with AI:** the product and calibration decisions ([docs/decisions.md](../docs/decisions.md)) and each
  person's individual reflection, written alone.
