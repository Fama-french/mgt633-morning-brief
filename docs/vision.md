# Vision: what we're building and what "great" looks like

> Signed at kickoff on Dec 10. Full record: [kickoff-decisions.md](kickoff-decisions.md). Log: [decisions.md](decisions.md).

## 1. The final goal in one sentence

**A personalized 5-minute morning brief for one analyst: the 3 things *they* must know, every fact linked
and checked in code, every interpretation labeled, and no trade calls. The video's signature moment: same
morning, two readers, two different top-3s.**

Target tier: **"It works"**: a build that runs, a solid report, real tests and real costs. Talking to Charles's
friend (a real analyst) is a cheap bonus that can lift us higher.

## 2. The two readers

| | **Maya, oil & gas commodity analyst** | **Daniel, CRE credit analyst** |
|---|---|---|
| Who | Analyst at a mid-size asset manager; follows WTI, Brent and Henry Hub plus ~10 small-cap US exploration & production / oilfield-services names | Credit analyst covering commercial-real-estate lenders and office/retail REITs (~4 names) |
| Morning | 7:15–8:25 scan; 8:30 commodities meeting | Same window; 8:30 credit call |
| Cares about | Company-specific drops (vs XOP / crude), crude & gas moves, 8-K/10-Q items (guidance, impairments, hedging, debt) | Drops in CRE names, CRE charge-offs/impairments, 10y yield & credit spreads |
| Pain | Small caps have little or no analyst coverage, so the signal is in filings and alerts are noisy | CRE stress is buried in filings he doesn't have time to read |
| Top-3 test | "Would Maya raise this at 8:30?" | "Would Daniel flag this on the credit call?" |

**Same morning, different briefs.** Both readers get the same frozen snapshot. A crude sell-off leads Maya's
brief; it reaches Daniel's only if it touches CRE (e.g., a Houston-heavy office REIT, the suggested overlap).
A 10y yield jump leads Daniel's and may be left out of Maya's.

**Opaque angle:** thinly covered small caps, where filings come first and alerts are noisy.

## 3. What the product looks like

```
MORNING BRIEF: Maya (Oil & gas) · Thu Dec 10, 2026 · as of 06:00 ET

1. PRRX −12.4% yesterday; XOP −1.1%, WTI −0.8%: a company-specific move
   FACTS   • Closed at $8.42, down 12.4% on 4.0× average volume  [Alpha Vantage]
           • No 8-K filed as of 06:00 ET  [EDGAR]
           • A news story cites unnamed sources on a possible production shortfall  [link]
   READ    One possible explanation: the market reacted to the production report, which no filing confirms. (confidence: low)
   CHECK   • Watch EDGAR for an 8-K today • Compare with Q3 production guidance in the 10-Q • Peers at the open
2. ...
3. ...
— Needs review (1): stopped by the number check ▸   — Left out for you (4) ▸   — Quiet tickers ▸
```

**App (Streamlit), 3 pages:** **Brief** (choose a reader and morning; top items, sources, plus a "Needs review" section
for items the checks stopped) · **Behind the scenes** (exact prompt, tokens, cost, model, check report) ·
**My profile** (tickers, priorities, thresholds).

**The AI lives behind the scenes:** a script builds each brief early in the morning, and the app only displays it.

## 4. Autonomy (signed as written)

| Alone | A person approves | Never |
|---|---|---|
| Gather data, compute moves, detect splits/dividends, summarize, rank, flag questions | Anything a check stopped; any trade (always the analyst); profile changes; new data sources | Buy/sell/hold or position size; a price target as fact; later news explaining an earlier move; browsing during a run |

## 5. What "correct" looks like

For each locked morning (Dec 10 and Dec 11, 06:00 ET) and each reader, written **before** we run anything:
the items that must be in the top 3 (several orderings allowed), the items that must not appear, the
expected behavior on each trap, and the rule that every link supports its claim and every number matches the data.

**Planted traps (fictional tickers):** ex-dividend drop · two sources disagree on a number · rumor in the
news vs the SEC filing · hidden instruction in a news article · drop with no news (must not invent a reason).

## 6. Why ours, and not Bloomberg / Yahoo / just asking ChatGPT?

| Existing | What it does | What it doesn't |
|---|---|---|
| Bloomberg / terminal alerts | Fast, complete, ~$2.5k/month per seat | Floods the reader, doesn't rank for *this* reader |
| Yahoo Finance / Seeking Alpha watchlists | Free price alerts + news | No filings-first view, no ex-dividend sanity check, no fact/opinion split |
| Asking ChatGPT/Claude/Perplexity | Fluent summary | May use hindsight, numbers not checked, may give trade calls, not repeatable |
| **Morning Brief** | Ranks for one reader, filings-first for thin-coverage names, **every number re-checked in code**, refuses advice, shows its cost | Not real-time; US sources; two sectors in v1 |

(Lourdes's market-scan issue turns this into a sourced report section.)

## 7. Scope guardrails

v1 = **2 readers (oil & gas, CRE), 1 event type (sharp price decline), 2 locked mornings, ~22–25 test cases, 5 traps.**
Everything else goes to "Limits & next steps": more sectors and event types, email delivery, live scheduling, more languages.
