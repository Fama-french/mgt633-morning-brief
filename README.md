# Morning Brief — an AI market-intelligence briefing for one analyst's morning

**MGT 633 Advanced Topics in Business & Society — Final Project ("Put AI to Work")**
Path **C** (a real app, outside the Claude window). Due **Friday Dec 18, 2026, 11:59 pm ET**.

Team: Leo · Lourdes · Anna · Karl · Charles

---

## For the grader: see it in 2 minutes (no API key, no account)

- **Code on GitHub** (history, pull requests, who did what): https://github.com/Fama-french/mgt633-morning-brief
- **Open it online, nothing to install:** https://fama-french.github.io/mgt633-morning-brief/ (the app runs in your
  browser on the saved real runs; first load takes 20–40 s).
- **Watch:** [`video/Morning_Brief_Demo.mp4`](video/Morning_Brief_Demo.mp4) (4:38). **Read:** `report/MorningBrief_Report.pdf`.
- **Try the app** on the real runs already saved in `runs/` (Python 3.11+):

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app/app.py          # opens http://localhost:8501
```
Pick the morning of Dec 10 in the sidebar, then switch the reader between Maya and Daniel at the top of the page: same
data, two different briefs. **Behind the Scenes** shows the prompt, tokens and cost of that run; "Needs review" shows
what the checks stopped.

- **Check it offline:** `python -m unittest discover -s pipeline -t .` and `python -m pipeline.brief.check` run on frozen
  data with no network. Re-running the AI step itself (`python -m pipeline.run_morning ...`) needs Claude Code or an
  OpenRouter key, so the saved runs are what the app shows.

---

## What we are building (one paragraph)

Every morning, an analyst has ~5 minutes before the 8:30 meeting to answer: *"What happened overnight
that I need to know?"* Morning Brief builds a personalized brief for two readers: **Maya, an oil & gas
commodity analyst** (crude, natural gas, ~10 thinly covered small-cap producers), and **Daniel, a CRE credit
analyst**. It reads a frozen snapshot of public data (Alpha Vantage prices and news, SEC EDGAR filings,
FRED rates) and detects **sharp price declines** in code. Claude then writes each reader's brief: the top developments
*for that reader*, with **facts (linked to the source) kept separate from interpretation**, and **"what I'd
check next"** instead of a trade call. Every number is re-checked in code; anything that fails a check goes to
**"needs review"** instead of the brief. **Same morning, two readers, two different top-3s.**

Decisions were signed at kickoff: [docs/kickoff-decisions.md](docs/kickoff-decisions.md).
Read [docs/vision.md](docs/vision.md) first — it describes the reader, the final product and what "great" looks like.

## How the pieces fit

```
 data/snapshots/<date>/      pipeline/fetch      pipeline/detect      pipeline/brief       pipeline/verify       app/
 (frozen public data   ──►  (Alpha Vantage,  ──► (price drops,    ──► (Claude writes  ──► (numbers, links,  ──► (Streamlit page:
  + planted traps)           EDGAR, FRED)        splits, divs)        JSON brief per      timeline, advice,     brief, review queue,
                                                                     reader profile)      injection checks)     behind the scenes)
                                                                                              │
                                                                     runs/<date>/<profile>/ ◄─┘  (outputs + token logs = our evidence)
```

## Repo map

| Folder | What lives there | Rubric item it feeds |
|---|---|---|
| [docs/](docs/) | Vision, assignment summary, professor feedback, architecture, decisions, plan | 1. User & job |
| [profiles/](profiles/) | The two analyst reader profiles (YAML) | 1, 3 |
| [data/](data/) | Frozen snapshots of public data + planted trap documents | 2, 3 |
| [pipeline/](pipeline/) | The build: fetch → detect → brief → verify | 2. It works |
| [app/](app/) | The Streamlit app a non-Claude user opens | 2. It works |
| [tests/](tests/) | Answer key (written FIRST), test cases, runner, results tables | 3. Is it any good? |
| [costs/](costs/) | Token logs from real runs, pricing, cost model | 4. What it costs |
| [safety/](safety/) | Autonomy lines, rules-in-code vs rules-in-words, defense demos | 5. How much on its own? |
| [report/](report/) | One markdown file per report section + appendix → final PDF | All |
| [video/](video/) | Script, shot list, recording checklist | Video |
| [runs/](runs/) | Output of real pipeline runs (briefs, verifier reports, token logs) | Evidence for 2–5 |

Every folder has its own README: **what goes there, who owns it, what "done" means.**

## Quick start (every team member must do this once — it's graded)

```bash
git clone https://github.com/Fama-french/mgt633-morning-brief.git
cd mgt633-morning-brief
python -m venv .venv
# Windows: .venv\Scripts\activate     Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then fill in your own free keys (only needed to FETCH new data)

# Run the whole pipeline on the frozen snapshot (no data keys needed):
python -m pipeline.run_morning --date 2026-12-10 --profile all

# Open the app:
streamlit run app/app.py
```

The AI step uses **Claude Code on your own Yale login** by default (`claude` must be installed and
logged in). The model comparison uses an **OpenRouter key** (Leo shares it privately, never in the repo); see [pipeline/README.md](pipeline/README.md).

When you've run it end to end, tick your name in issue **#28 "Everyone runs the build"** — the
individual reflection must confirm it.

## How we work

- One **GitHub issue = one task** (30 issues, grouped by dated milestones M1–M6, owner shown as an `owner:<name>` label). Start with **#1** (lock decisions) and **#2** (setup). Pick yours, branch as `<issue#>-short-name`, open a PR into `main`.
- Rules for humans: [CONTRIBUTING.md](CONTRIBUTING.md). Rules for your Claude agent: [CLAUDE.md](CLAUDE.md).
- The plan and owners: [docs/plan.md](docs/plan.md).

## Hard rules (from the assignment)

- **Public or made-up data only.** No confidential employer data, no personal data about real people.
- **No keys or passwords anywhere** — not in files, screenshots or the video. `.env` is git-ignored.
- **Every number in the report must come from a real run** stored in `runs/` or `tests/results/`.
- **Individual reflections are written by each person, by hand** — they never go in this repo.
