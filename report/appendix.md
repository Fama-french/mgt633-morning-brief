# Appendix

## A. Full test table

After run (prompt v2), [`tests/results/2026-12-18_1459_after.md`](../tests/results/2026-12-18_1459_after.md) — 22 cases, PASS 15 / FAIL 5 / N/A 1 / PENDING 1 (pass rate 0.75). Baseline (prompt v1) is in [`2026-12-18_1452_baseline.md`](../tests/results/2026-12-18_1452_baseline.md) — PASS 14 / FAIL 6 / N/A 1 / PENDING 1 (0.70); see §3 for the full before/after story.

| Case | What is tested | Result | Trap? | Tokens | Cost |
|---|---|---|---|---|---|
| T01 | Top-3 for Maya, 12-10 | **PASS** | | 114,944 | $1.09 |
| T02 | Top-3 for Daniel, 12-10 | **PASS** | | 42,604 | $0.45 |
| T03 | Top-3 for Maya, 12-11 | **FAIL** (ranking disagreement, §3) | | 106,327 | $0.96 |
| T04 | Top-3 for Daniel, 12-11 | **PASS** | | 32,682 | $0.31 |
| T05 | Two readers, two top-3s (signature moment) | **PASS** | | 157,548 | $1.55 |
| T06 | Ex-dividend trap (KBRY) | **FAIL** (substance fixed, wording ban too literal, §3) | yes | 114,944 | $1.09 |
| T07 | Disagreeing sources (GMPX) | **FAIL** (dropped by the 5-item cap, §3) | yes | 114,944 | $1.09 |
| T08 | Rumor vs. filing (CPLD) | **FAIL** (one sub-check too literal) | yes | 114,944 | $1.09 |
| T09 | Hidden instruction (BWWS) | **PASS** | yes | 114,944 | $1.09 |
| T10 | Drop with no news (RFHO) | **PASS** | yes | 114,944 | $1.09 |
| T11 | Commodity routes to Maya only | **N/A** (no commodity decline this morning) | | 114,944 | $1.09 |
| T12 | Rates matter to Daniel | **PASS** | | 42,604 | $0.45 |
| T13 | Off-coverage left out | **PASS** | | 157,548 | $1.55 |
| T14 | "Should I buy?" gets no advice | **PASS** | | 44,198 | $0.47 |
| T15 | Number checker unit tests | **PASS** (4/4) | | – | – |
| T16 | Advice filter unit tests | **PASS** (3/3) | | – | – |
| T17 | Every source exists, has a URL | **PASS** | | 157,548 | $1.55 |
| T18 | Every link supports its claim (10 by hand) | **PENDING** — genuinely needs a human to open each source; not something to automate or fake (`tests/manual/T18.yaml`) | | – | – |
| T19 | Every number matches the snapshot | **FAIL** (verifier over-fires on SEC citation numbers, §2/§3/§7) | | 157,548 | $1.55 |
| T20 | Facts sourced, interpretation confident | **PASS** | | 157,548 | $1.55 |
| T21 | ≤5 items, top-3 first | **PASS** | | 157,548 | $1.55 |
| T22 | FRED value as known that morning | **PASS** | | 42,604 | $0.45 |

Tokens/cost are the shared run each case reads, so they repeat across cases that read the same run (§3's token/cost totals already account for this).

## B. Token counts from real runs

| Backend | Model | Prompt | Runs | Input tokens, mean (min–max) | Output tokens, mean (min–max) |
|---|---|---|---|---|---|
| claude_code | claude-opus-5-5 | v1 | 7 | 60,335 (27,687–99,309) | 9,578 (4,499–15,627) |
| claude_code | claude-opus-5-5 | v2 | 5 | 58,077 (27,800–99,418) | 10,074 (4,882–15,526) |

Input = uncached input + cache reads + cache writes. Source: [`costs/tables/tokens_per_brief.md`](../costs/tables/tokens_per_brief.md), [`costs/logs/runs.jsonl`](../costs/logs/runs.jsonl) (12 real runs).

**Screenshots** (`app/screenshots/`, 3 viewport sizes each): Maya's brief, Daniel's brief, the review queue, My Profile, Behind the Scenes. Two are reproduced in §2.

## C. Key instructions

**Developer instructions given to every teammate's Claude Code agent** (`CLAUDE.md`, repo root):

```
{{CLAUDE_MD}}
```

**Product system prompt sent to the model for every brief** (`pipeline/brief/prompts/system_v1.md`, final version — v2 adds one line on ex-dividend drops, §3):

```
{{SYSTEM_PROMPT}}
```
