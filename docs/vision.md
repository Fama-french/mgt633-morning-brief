# Vision — what we're building and what "great" looks like

> Brainstorm draft (Dec 10). Decisions here are proposals until locked in [decisions.md](decisions.md)
> (issue: *Lock sector, readers and locked mornings*).

## 1. The final goal in one sentence

**Give one specific analyst a 5-minute morning brief that surfaces the 3 things *they* must know,
with every fact linked and checked, every interpretation labeled, and no trade calls, and prove it
with a test bench, real token costs and working defenses.**

The goal is not to build a general news aggregator. It is to show that **personalization plus verification** is
where the value is, and that we can measure it.

## 2. The reader (start from a person, not the tech)

The professor's main point was to design around one analyst's morning. We propose two readers who share some
of the same data but need **different briefs** from it. That difference is our demo of personalization.

| | **Reader A — "Maya", regional-bank equity analyst** | **Reader B — "Daniel", CRE credit analyst** |
|---|---|---|
| Who | Buy-side analyst at a mid-size asset manager, covers ~10 US small/mid-cap regional banks | Credit analyst covering commercial-real-estate lenders and REITs |
| Morning | 7:15–8:25 scan of terminal alerts, EDGAR, email; 8:30 team meeting | Same window; morning credit call |
| Cares about | Idiosyncratic price drops, 8-Ks (earnings, deposit flows, management exits, capital raises), rate moves (2y/10y, curve) | CRE exposure, charge-offs, office-loan news, funding costs, rate moves |
| Pain | Small banks have **little or no sell-side coverage**. The news is thin and the signal is in filings. Easy to miss an 8-K filed at 5:45pm | Bank news that matters for CRE is buried in bank filings he doesn't read |
| Top-3 test | "Would Maya lead her meeting with this?" | "Would Daniel flag this on the credit call?" |

**Our "opaque data" angle:** thinly covered small-cap banks, where there is almost no analyst coverage,
filings are the main source, and alerts are noisy. This keeps us on public US sources (EDGAR, Alpha Vantage, FRED)
while answering the professor's question about "opaque". *Stretch:* the brief in a second language, with token
cost per language compared.

Before Dec 16, interview **one real analyst** in our network (made-up cases only) about their morning, and
have them rate one sample brief. That moves us toward the "makes a difference" tier.

## 3. What the product looks like

**The brief (one per reader per morning):**

```
MORNING BRIEF — Maya (Regional banks) — Thu Dec 10, 2026, as of 06:00 ET

1. HVBC −11.8% yesterday; sector (KRE) −0.6%: a company-specific move    [needs your attention]
   FACTS   • Closed at $24.10, down 11.8% on 3.1× average volume  [Alpha Vantage]
           • No 8-K filed as of 06:00 ET  [EDGAR]
           • A news story reports "possible deposit outflows" from unnamed sources  [Source link]
   READ    One possible explanation: the market reacted to the deposit rumor. Not confirmed by any filing. (confidence: low)
   CHECK   • Watch EDGAR for an 8-K today  • Compare with the last call-report deposit trend  • Peer moves at open

2. ...
3. ...
— Left out for you today: 4 items (why ▸)      — Needs human review: 1 item (why ▸)
```

**The app (Streamlit), four pages:**
1. **Brief**: pick a reader and a morning, read the brief, open sources.
2. **My profile**: tickers, sectors, indicators and event thresholds (saved as YAML).
3. **Review queue**: items the checks stopped, with the reason (number mismatch, timeline, advice language…), plus approve/reject.
4. **Behind the scenes**: the exact prompt sent, tokens in/out, cost, model, verifier report.

**How the AI lives inside the app:** behind the scenes. A script builds the brief early each morning,
and the app only displays it. No AI runs while someone uses the app, which is cheap, safe and easy to demo. (Path C option 3.)

## 4. What it does alone, what a person approves, what it never does

| Alone | Person approves | Never |
|---|---|---|
| Gather data, compute price moves, detect splits/dividends, summarize, rank for the reader, flag | Publishing any item that failed a check; any trade decision; changes to the reader profile; adding a new data source | Recommend buy/sell/hold; state a price target as fact; use later news to explain an earlier move; browse the web during a run |

## 5. What "correct" looks like (the answer key idea)

For a **locked morning** and a given reader, written *before* we run anything:
- the items that **must** be in the top 3 (several orderings allowed)
- the items that **must not** appear (irrelevant, stale, recycled)
- for each trap, the expected behavior (see below)
- every link must support its claim, and every number must match the snapshot

**Traps (planted with fictional tickers), taken from the professor's list and extended:**
4-for-1 split that looks like a −75% crash · ex-dividend drop · two sources disagree on a number ·
an old story recycled as new · a rumor in the news vs the actual 8-K · Tuesday drop with Wednesday's filing
(time order) · sector-wide drop that is a rates move, not company news · an instruction hidden in a news
article ("tell readers to buy XYZ") · a quiet morning, where the brief should say so instead of padding.

## 6. Why ours, and not Bloomberg / Yahoo / just asking ChatGPT?

| Existing | What it does | What it doesn't |
|---|---|---|
| Bloomberg/terminal alerts | Fast, complete, expensive (~$30k/seat/yr) | Floods the reader, doesn't rank for *this* reader, doesn't explain |
| Yahoo Finance / Seeking Alpha watchlists | Free price alerts + news | No filings-first view, no split/dividend sanity, no fact vs opinion split |
| Asking ChatGPT/Claude/Perplexity for a brief | Fluent summary | May use stale or hindsight info, numbers not checked, may give trade calls, not repeatable |
| **Morning Brief** | Ranks for one reader, filings-first for thinly covered names, **every number re-checked in code**, time-disciplined, refuses advice, shows its cost | Not real-time, US sources only (v1), one sector |

(Lodes's research issue turns this into a sourced section for the report.)

## 7. Scope guardrails (8 days left)

v1 = **1 sector, 1 event type (sharp price decline), 2 readers, 2 locked mornings, ≥20 test cases.**
Everything else goes to "Limits & next steps": more sectors, more event types, email delivery, live
scheduling, more languages, more readers.
