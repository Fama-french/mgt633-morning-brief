# Who did what, and how we used AI

> Owner: Leo (input from all). **Draft, Dec 13.** **TO FILL** at the end from the merged pull requests; each person
> confirms their own row. Target ≈ 150 words.

| Person | Built | Report |
|---|---|---|
| Leo | Lead and integration; brief generation (prompt, context, AI backends, schema check); submission | §2, §7, §8 |
| Karl | Data: fetchers, frozen snapshots, price-decline detection; cost model | §4 |
| Charles | Verifier (numbers, sources, timeline, advice, injection checks), defense demos, autonomy lines; analyst call (#19) | §5 |
| Anna | Answer key, planted traps, test runner, before/after measurement | §3 |
| Lourdes | Reader profiles, app, market scan, analyst interview, video | §1, §6 |

**Merged pull requests, by person** (GitHub, `Fama-french/mgt633-morning-brief`):
- **Leo:** #9, #21, #15, plus review/merge of most feature branches into `main`.
- **Karl:** #3, #4, #8, #16, and the 12-17 contract-change PR (FRED day-before, null commodity benchmarks, split-adjusted prev_close, manifest.status).
- **Charles:** #10/#11, #17/#19/#26 (defense demos, analyst interview, safety tables, §5 draft).
- **Anna:** #6, #7, #14 (planted traps, answer key + 22 cases, test runner).
- **Lourdes:** reader profiles (#5), market scan (#18), app (#13), report §1/§6 (#22), video script (#27).

**How we used AI.**
- **To build:** every merged pull request above that carries a "🤖 Generated with Claude Code" line in its description was built with Claude Code on that person's own branch — by that count, Leo, Karl, Charles, Anna and Lourdes all used it (Karl's earliest fetcher PR, #3/#36, is the one exception without the line). One shared instruction file ([CLAUDE.md](../CLAUDE.md), in the appendix) set the rules for every agent: no numbers without a source file, the answer key written before any run, no keys in the repo, and no individual reflections.
- **In the product:** Claude writes the brief (Opus 5.5 by default; Sonnet and Haiku compared in §4), with no web access and every output checked in code.
- **Answer key:** Anna's answer-key PR (#44) also carries the Claude Code line, so AI assisted in drafting it — but the key was still written and frozen *before* any model run on the final snapshot, and no key was ever edited to match an output (CLAUDE.md rule; changes logged in [`tests/answer_key/CHANGELOG.md`](../tests/answer_key/CHANGELOG.md) if any). AI drafting a document is not the same as AI choosing the answer from the data it's meant to test.
- **Not with AI:** the product and calibration decisions themselves (made by the team and logged in [docs/decisions.md](../docs/decisions.md)) and each person's individual reflection, written by that person alone.
