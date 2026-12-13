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

**Launch plan.** For the class, we launch once on the web: the script builds the briefs on a laptop, the outputs are
committed to GitHub, and a free hosted app displays them. Because the AI runs *before* deployment, the web server
never holds an API key. A firm would keep the same design and change only the operations:

| | What we did (class demo) | What a firm would change |
|---|---|---|
| Hosting | App on Streamlit Community Cloud, deployed from our GitHub repo (**TO FILL:** URL); briefs built locally with `run_morning` | A scheduled job runs the pipeline at 06:00 ET on trading days, on the firm's own server |
| Accounts | Private app; viewers invited by email (team and instructor) | Firm single sign-on; each analyst sees only their own profile |
| Key | Only on the laptop that runs the pipeline (`.env`, git-ignored); none on the web server | The server's secrets store; a firm API key, not a personal Claude Code login |
| Monitoring | Each run's log, kept in the repo: tokens, cost, schema errors, stopped items | Alerts on a failed run, a broken reply, a jump in stopped items or a daily cost cap; ten source links spot-checked weekly |
| Monthly bill | Hosting free; AI cost **TO FILL** from `costs/logs/runs.jsonl` | **TO FILL** from [costs/tables/](../costs/README.md): API cost at expected volume + paid Alpha Vantage tier + hosting |
