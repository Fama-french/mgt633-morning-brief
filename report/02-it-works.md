# 2. It works

> Owner: Leo. **Draft, Dec 13.** The parts marked **TO FILL** need the first real run (#12) and the cost tables (#16).
> Every number links to a file. Target ≈ 400 words.

**What happens at 06:00.** One command, `python -m pipeline.run_morning --date 2026-12-10 --profile all`, builds both
briefs from a frozen snapshot of that morning. Each step writes a file the next one reads, so each can be checked alone:

| Step | Done by | What it does | Evidence |
|---|---|---|---|
| Load | Code | Prices, SEC filings and rates as known at 06:00 ET, nothing later | [snapshot](../data/README.md) |
| Detect | Code | Sharp price declines, adjusted for splits and dividends, vs the sector ETF | `events.json` |
| Select | Code | Only this reader's companies and indicators; documents fenced as data | `prompt.txt` |
| Write | **AI** | Ranked brief as structured data: sourced facts, labeled interpretation, what to check next | `brief.json` |
| Check | Code | Numbers, sources, timeline, advice, hidden instructions (§5) | `verified.json` |
| Show | App | Published items; stopped items under "Needs review" | [app](../app/README.md) |

The AI does one step. The code before it decides what the AI may see; the code after it decides what the reader sees.

**One real run, start to finish.** **TO FILL** from [runs/2026-12-10/](../runs/README.md): Maya's brief (screenshot);
her top item traced from event to checked figures; one item a check stopped, and why; Daniel's different top 3 on the
same morning (screenshot); tokens, cost and time from `run_log.json`.

**How the AI lives in the app: behind the scenes.** A script builds the brief before the analyst arrives; the app only
displays it (**TO CHECK:** name the assignment's other two options). This means every item is checked *before* anyone
reads it, a run can be repeated exactly (which is what makes our tests possible, §3), and the cost is one logged call per
reader per morning (§4). The trade-off: no follow-up questions in v1 (§7).

**Launch plan (proposal).**

| | |
|---|---|
| Hosting | A scheduled job on a small cloud server runs the pipeline at 06:00 ET on trading days; the app runs on the same server |
| Accounts | Firm single sign-on; each analyst sees only their own profile; profile changes need approval (§5) |
| Key | In the server's secrets store, read at run time; never in code, repo or app. Production uses a firm API key, not a personal Claude Code login |
| Monitoring | Each run logs tokens, cost, schema errors and stopped items. Alerts on a failed run, a broken reply, a jump in stopped items, or a daily cost cap; a person spot-checks ten source links a week |
| Monthly bill | **TO FILL** from [costs/tables/](../costs/README.md): API cost at expected volume + paid Alpha Vantage tier + hosting |
