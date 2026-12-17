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

**TO FILL:** links to each person's merged pull requests.

**How we used AI.**
- **To build:** each of us worked with Claude Code on their own branch (confirmed: Leo, Charles; **TO CHECK**: Karl, Anna, Lourdes). Charles used it for the verifier, its tests, the defense demo tool, the safety docs and the §5 draft; the analyst call itself was a real conversation ([notes](../docs/research/analyst-interviews.md)). One shared instruction file ([CLAUDE.md](../CLAUDE.md), in the appendix) set the rules for every agent, among them: no numbers without a source file, the answer key written before any run, no keys in the repo, and no individual reflections.
- **In the product:** Claude writes the brief (Opus 5.5 by default; Sonnet and Haiku compared in §4), with no web access and every output checked in code.
- **Not with AI:** the decisions themselves (made by the team and logged in [docs/decisions.md](../docs/decisions.md)) and each person's reflection. **TO CHECK** with Anna: were the answer key's expected answers written without AI? If so, say it here.
