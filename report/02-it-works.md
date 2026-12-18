# 2. It works

> Owner: Leo. Filled 2026-12-18 (Lourdes, with Claude Code) from the real run (#12/#28) and the cost tables (#16).
> Every number links to a file. Target ≈ 400 words.

**What happens at 06:00.** One command, `pipeline.run_morning --date 2026-12-10 --profile all`, builds both
briefs from a frozen snapshot. Each step writes a file the next one reads, so each can be checked alone:

| Step | Done by | What it does | Evidence |
|---|---|---|---|
| Load | Code | Prices, filings, rates as of 06:00 ET | [snapshot](../data/README.md) |
| Detect | Code | Price declines vs. sector ETF | `events.json` |
| Select | Code | Reader's companies/indicators only; docs fenced as data | `prompt.txt` |
| Write | **AI** | Ranked brief: sourced facts, labeled interpretation, check-next | `brief.json` |
| Check | Code | Numbers, sources, timeline, advice, injection (§5) | `verified.json` |
| Show | App | Published items; stopped ones under "Needs review" | [app](../app/README.md) |

The AI does one step; code decides what it sees before, and what the reader sees after. One real run
([runs/2026-12-10/](../runs/README.md)) gave Maya 4 published items, 1 stopped; Daniel 2 published, 2 stopped
— same morning, two different briefs:

![Maya's brief: Brent and Henry Hub jump, ranked and sourced, facts separated from interpretation.](../app/screenshots/1440x900_02_brief_maya.png)

Maya's top item traces to checked figures: Brent $95.19→$101.36, Henry Hub $2.54→$3.09, WTI barely moved
($83.58→$84.21) — flagged unexplained (confidence: low) rather than guessed. Her *highest-ranked* item — RFHO
down 11.08% on 4.67x volume — was itself sent to "Needs review": a real, useful item stopped by a false alarm,
its "what to check next" text naming SEC item numbers ("2.02, 2.06, 7.01, 8.01") the number checker read as
unverified figures ([`verified.json`](../runs/2026-12-10/maya_oil_gas/verified.json); more in §7).

![Daniel's brief on the same morning: Treasury yields and credit spreads, not oil and gas.](../app/screenshots/1440x900_01_brief_daniel.png)

Daniel's top item is the 10-year Treasury above 5% while IG spreads widen — absent from Maya's brief. Two of his
four items hit the same SEC-citation false alarm. Tokens/cost/time: Maya 15,627/$1.10/129.5s; Daniel
7,932/$0.42/63.1s ([`run_log.json`](../runs/2026-12-10/maya_oil_gas/run_log.json); §4).

**Behind the scenes.** A script builds the brief before the analyst arrives, reproducible and pre-checked —
what makes our tests possible (§3). Trade-off: no follow-up questions in v1 (§7).

**Launch plan.** For class we don't deploy online: the script builds briefs on a laptop, each of us runs the
app locally ([app/README.md](../app/README.md)) for "everyone runs it" (#28). We scoped Streamlit Community
Cloud hosting but didn't execute it — not required, not published without the team's sign-off. A firm keeps
the design, changes only the operations:

| | Class demo | A firm |
|---|---|---|
| Hosting | Not deployed; local `run_morning` + app | Scheduled 06:00 ET job, own server |
| Accounts | Local only | Firm SSO; each analyst sees only their profile |
| Key | `.env`, git-ignored, laptop only | Server secrets store; firm API key |
| Monitoring | Run log: tokens, cost, errors, stopped items | Alerts on failures, cost cap; 10 links/week |
| Monthly bill | $0 (not deployed); **$21.46** AI at class volume | **$4,876.61** AI + $49.99 data + server (not priced) |

([launch bill](../costs/tables/launch_bill.md))
