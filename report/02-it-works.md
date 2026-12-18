# 2. It works

> Owner: Leo. Filled 2026-12-18 (Lourdes, with Claude Code) from the real run (#12/#28) and the cost tables (#16).
> Every number links to a file. Target ≈ 400 words.

**What happens at 06:00.** One command, `python -m pipeline.run_morning --date 2026-12-10 --profile all`, builds both
briefs from a frozen snapshot of that morning. Each step writes a file the next one reads, so each can be checked alone:

| Step | Done by | What it does | Evidence |
|---|---|---|---|
| Load | Code | Prices, filings, rates as of 06:00 ET only | [snapshot](../data/README.md) |
| Detect | Code | Price declines vs. the sector ETF, split/dividend-adjusted | `events.json` |
| Select | Code | This reader's companies/indicators only; documents fenced as data | `prompt.txt` |
| Write | **AI** | Ranked brief: sourced facts, labeled interpretation, what to check next | `brief.json` |
| Check | Code | Numbers, sources, timeline, advice, injection (§5) | `verified.json` |
| Show | App | Published items; stopped ones under "Needs review" | [app](../app/README.md) |

The AI does one step; code decides what it sees before, and what the reader sees after.

**One real run, start to finish.** `python -m pipeline.run_morning --date 2026-12-10 --profile all` on the final
snapshot ([runs/2026-12-10/](../runs/README.md)) gave Maya 4 published items, 1 stopped; Daniel 2 published, 2
stopped — same morning, two different briefs:

![Maya's brief: Brent and Henry Hub jump, ranked and sourced, facts separated from interpretation.](../app/screenshots/1440x900_02_brief_maya.png)

Maya's top item traces to checked figures: Brent $95.19→$101.36, Henry Hub $2.54→$3.09, while WTI barely moved
($83.58→$84.21) — flagged unexplained (confidence: low) rather than guessed.

**One item a check stopped, and why.** Maya's *highest-ranked* item — RFHO down 11.08% on 4.67x volume — was itself
sent to "Needs review": not a wrong fact, but its "what to check next" text named SEC item numbers ("8-K Items 2.02,
2.06, 7.01, 8.01") the number checker read as unverified figures. A real, useful item stopped by a false alarm
([`verified.json`](../runs/2026-12-10/maya_oil_gas/verified.json); more in §7).

![Daniel's brief on the same morning: Treasury yields and credit spreads, not oil and gas.](../app/screenshots/1440x900_01_brief_daniel.png)

Daniel's top item is the 10-year Treasury above 5% while IG spreads widen — absent from Maya's brief entirely.
Two of his four items hit the same SEC-citation false alarm. Tokens/cost/time: Maya 15,627 output tokens, $1.10,
129.5s; Daniel 7,932 tokens, $0.42, 63.1s ([`run_log.json`](../runs/2026-12-10/maya_oil_gas/run_log.json); §4).

**Behind the scenes.** A script builds the brief before the analyst arrives; the app only displays it (vs. the
assignment's other two options — our own live Claude Code login, or our own server API key — chosen because a
reproducible, pre-checked run is what makes our tests possible, §3). Every item is checked *before* anyone reads
it, a run repeats exactly, and cost is one logged call per reader per morning (§4). Trade-off: no follow-up
questions in v1 (§7).

**Launch plan.** For the class we don't deploy online: the script builds the briefs on a laptop, outputs are
committed to GitHub, and each of us runs the app locally (`streamlit run app/app.py`,
[app/README.md](../app/README.md)) to satisfy "everyone runs it" (#28). We scoped Streamlit Community Cloud
hosting but didn't execute it — not required, and not published without the whole team's sign-off. Because the AI
runs *before* deployment, the server would never hold an API key even if hosted. A firm keeps the design, changes
only the operations:

| | Class demo | A firm |
|---|---|---|
| Hosting | Not deployed; local `run_morning` + app | Scheduled 06:00 ET job, firm's own server, hosted continuously |
| Accounts | Local only | Firm SSO; each analyst sees only their profile |
| Key | `.env`, git-ignored, laptop only | Server secrets store; firm API key |
| Monitoring | Run log in repo: tokens, cost, errors, stopped items | Alerts on failures, cost cap; 10 links spot-checked weekly |
| Monthly bill | $0 (not deployed); **$21.46** AI at class volume | **$4,876.61** AI at 10k briefs, + $49.99 data, + server (not priced) |

([launch bill](../costs/tables/launch_bill.md))
