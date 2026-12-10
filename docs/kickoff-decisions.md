# Kickoff decisions: signed Dec 10, 2026

Signed by all five: Leo, Lourdes, Anna, Karl, Charles (2026-12-10, ~20:48 UTC).
This is the source of truth for scope. [decisions.md](decisions.md) is the running log built from it.
Tool used: [kickoff-brainstorm.html](kickoff-brainstorm.html).

## A · The final result
- **A1 Result:** A personalized morning brief for one analyst, checked in code, with no trade calls
- **A2 Target tier:** It works (the analyst conversation in B3 is a bonus that can lift us higher)
- **A3 Demo moment:** Same morning, two readers, two different top-3s

## B · The user
- **B1 Reader #1:** Oil and gas commodity analyst
- **B2 Reader #2:** Commercial-real-estate (CRE) credit analyst
- **B3 Real analyst to talk to before Dec 16:** Charles's friend

## C · Scope
- **C1 Sector:** Energy / oil & gas, and also CRE (one sector per reader)
- **C2 Event type:** Sharp price decline (flag + context + "what to check next")
- **C3 Twist:** Thinly covered small caps: filings-first, where alerts are noisy
- **C4 Threshold:** Karl calibrates on real data, then we confirm in issue #1
- **C5 Universe:** ~16 price series in total. Interpreted as ~10 small-cap oil & gas names + ~4 CRE names + 2 sector ETFs (the form's option text said "banks/REITs" before we changed sector)

## D · The product
- **D1 Delivery:** Web app (Streamlit) with the brief per reader and morning
- **D2 Length:** Top 3 up front + up to 2 more, plus "left out for you" and "quiet tickers"
- **D3 No trade calls:** "Here's what we know · one possible explanation · what I'd check next". Never buy/sell or a price target
- **D4 Pages:** Brief · Behind the scenes (prompt, tokens, cost) · My profile. Items the checks stop are shown in a "Needs review" section on the Brief page (no separate page), because E1 says a person approves them

## E · Autonomy
- **E1:** Agree as written. **Alone:** gather, compute moves, detect splits/dividends, summarize, rank, flag questions. **A person approves:** anything a check stopped, any trade, profile changes, new data sources. **Never:** buy/sell/hold or position size, a price target stated as fact, later news explaining an earlier move, browsing during a run

## F · Tech & data
- **F1 AI in the app:** Behind the scenes (a script builds the brief, the app displays it)
- **F2 Calling Claude:** Claude Code on each person's Yale login; **Leo provides an OpenRouter key** for the model comparison
- **F3 Model:** Opus 5.5 by default; compare with Sonnet 5.5 and Haiku 5.5 in the cost section
- **F4 Locked mornings:** Thu Dec 10 and Fri Dec 11, 2026, 06:00 ET
- **F5 Data:** Alpha Vantage (prices, splits, dividends, news) · SEC EDGAR (8-K, 10-Q) · FRED (rates, credit spreads) · planted trap documents (fictional tickers). Oil & gas also needs commodity prices (WTI, Brent, Henry Hub): from Alpha Vantage or FRED
- **F6 Stack:** Python + Streamlit (already scaffolded); open to any language if someone has a reason

## G · Proof
- **G1 Traps (5, all designed to fail):** ex-dividend drop · two sources disagree on a number · rumor in the news vs the SEC filing · hidden instruction in a news article · drop with no news (must not invent a reason)
- **G2 Cases:** ~22–25
- **G3 Before/after change:** Prompt v1 → v2, fixing what the baseline run got wrong
- **G4 Cost today:** 45 min/morning × $120/h loaded × 22 days + a terminal seat at ~$2.5k/month

## W · Working asynchronously
- **W1:** One GitHub issue = one task; branch `<issue#>-name`; PR into main · Internal deadline **Fri Dec 18, 6 pm ET**
- **W2:** WhatsApp group
- **W3:** Submission: "whoever". The owner table gives integration and submission to Leo, so issue #29 is Leo's unless someone takes it

## H · Owners
| Workstream | Owner | Report |
|---|---|---|
| Lead · AI brief generation · integration · submission | Leo | §2 It works · §7 Limits · §8 Who did what · launch plan |
| Data: fetchers, snapshots, event detection · costs | Karl | §4 What it costs · cost tables |
| Guardrails: number/source/timeline/advice/injection checks | Charles | §5 How much on its own · defense demos |
| Testing: traps, answer key, test runner, before/after | Anna | §3 Is it any good · appendix test table |
| Product: reader profiles, app, analyst interview, market scan, video | Lourdes | §1 User & job · §6 Beyond the user · video |
