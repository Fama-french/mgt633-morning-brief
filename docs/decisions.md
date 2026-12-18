# Decision log

Signed at kickoff on Dec 10 ([kickoff-decisions.md](kickoff-decisions.md)). Add later decisions below with date + who.
Agents: don't change a decision on your own. Propose it in a PR.

| # | Date | Decision | Status | Who |
|---|---|---|---|---|
| D1 | 12-10 | Path C, AI runs **behind the scenes** (script builds the brief; app only displays) | Signed | Team |
| D2 | 12-10 | Readers: **Maya, oil & gas commodity analyst** and **Daniel, CRE credit analyst**. Same locked morning, different briefs | Signed | Team |
| D3 | 12-10 | Event type: **sharp price decline**, on stocks and on commodity prices (WTI, Brent, Henry Hub) | Signed (commodity part: Karl to confirm in #1) | Team |
| D4 | 12-10 | Locked mornings: **2026-12-10 06:00 ET** and **2026-12-11 06:00 ET** | Signed | Team |
| D5 | 12-10 | Universe ≈ 10 small-cap oil & gas names + ≈ 4 CRE names + XOP + XLRE (≈ 16 price series). Final, no changes from the preliminary list in #1: Maya [HPK, REPX, VTS, WTI, SD, BKV, DEC, PUMP, ACDC, TTI], Daniel [IVT, CUZ, TRTX, HTH] | Signed 12-18 | Karl (proposed), Leo + Lourdes (approved, #1) |
| D6 | 12-10 | Decline threshold, calibrated by Karl on 97 trading days (2026-07-24..2026-12-09), parity-checked against #8 (0 diffs): Maya −5% / −3pp (0.649 events/day); Daniel −3% / −2pp (0.082 events/day — CRE names rarely drop 3% in a day, a finding not a defect); commodities (Maya only) −5%, 0 events on the two locked mornings | Signed 12-18 | Karl (proposed), Leo + Lourdes (approved, #1, PR #59) |
| D7 | 12-10 | AI backend: Claude Code on own Yale login; **OpenRouter key (from Leo)** for the model comparison | Signed | Team |
| D8 | 12-10 | Default model Opus 5.5; compare Sonnet 5.5 and Haiku 5.5 in the cost section | Signed | Team |
| D9 | 12-10 | App pages: Brief (with a "Needs review" section), Behind the scenes, My profile | Signed | Team |
| D10 | 12-10 | 5 planted traps (fictional tickers): ex-dividend drop, sources disagree, rumor vs filing, hidden instruction, drop with no news | Signed | Team |
| D11 | 12-10 | ~22–25 test cases; before/after = prompt v1 → v2 | Signed | Team |
| D12 | 12-10 | Today's cost: 45 min × $120/h × 22 days + ~$2.5k/month terminal seat | Signed | Team |
| D13 | 12-10 | Target tier: "It works"; talk to Charles's friend (an analyst) as a bonus | Signed | Team |
| D14 | 12-10 | Python + Streamlit; WhatsApp for chat; GitHub issues/PRs for work; internal deadline Fri 12-18 6 pm ET | Signed | Team |
