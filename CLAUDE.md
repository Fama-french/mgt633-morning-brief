# CLAUDE.md — instructions for every teammate's Claude agent

You are helping one member of a 5-person MBA team build **Morning Brief** for the MGT 633 final
project (due **Fri Dec 18, 2026, 11:59 pm ET**). Several agents work on this repo in parallel, each
for a different person, each on its own branch. Read this file fully before doing anything.

## 1. Orient yourself first

1. Read `README.md`, then `docs/vision.md` (the product), then `docs/architecture.md` (the data contracts).
2. Ask your human which **GitHub issue** they are working on (`gh issue view <n>`). Work only on that scope.
3. Read the README of the folder(s) the issue touches. It says what "done" means there.

## 2. Workflow rules

- Never commit to `main` directly. Branch: `git checkout -b <issue#>-short-name` from an up-to-date `main`.
- Small commits, clear messages. Open a PR with `gh pr create` and write `Closes #<issue>` in the body.
- Before opening the PR: `git fetch origin && git rebase origin/main` (or merge) and resolve conflicts.
- **Don't edit files owned by another workstream** unless the issue says so. If a shared contract
  (`pipeline/schemas.py`, `docs/architecture.md`, `data/` snapshot format, `pipeline/brief/brief_schema.json`)
  must change, say so in the PR description under **"Contract change"** and update `docs/architecture.md` in the same PR.
- If you change how something runs, update that folder's README in the same PR.
- Python 3.11+, standard library first. Add a dependency only if needed, and add it to `requirements.txt`.

## 3. Product rules (these ARE the project — don't break them)

- **Facts vs interpretation.** Every brief item separates facts (each with a `source_id`) from interpretation.
- **No investment advice.** The product never says buy/sell/hold, never gives a price target, never
  sizes a position. It offers "what I'd check next". This is enforced in code (`pipeline/verify/`) — don't weaken it.
- **Time discipline.** A source published *after* an event can be reported, but never used to explain that event.
- **Every number is checked in code** against the snapshot. Don't add output fields that bypass the checker.
- **No browsing during a brief run.** The AI step only sees the snapshot. Never give it web tools.
- **Tests run offline** on frozen snapshots in `data/snapshots/`. Never fetch live data inside tests.
  Alpha Vantage free tier ≈ 25 requests/day — always cache, never re-fetch what is already saved.

## 4. Evidence rules (grading depends on this)

- A claim without evidence earns at most half credit. Save evidence:
  real run outputs → `runs/<date>/<profile>/`, test results → `tests/results/`, token logs → `costs/logs/`.
- **Never invent, estimate or "round nicely" a number** that goes in the report. Numbers come from files in the repo.
- **The answer key (`tests/answer_key/`) is written before running the tests.** Never edit an answer key
  to match an output. If the key is genuinely wrong, the human records the change and the reason in `tests/answer_key/CHANGELOG.md`.

## 5. Safety & data rules

- Public or made-up data only. Planted trap documents use **fictional companies/tickers** and are marked `"planted": true`.
- **Never write, print, commit or screenshot a secret.** Keys live only in `.env` (git-ignored). The EDGAR
  User-Agent contact string also lives in `.env`, never in code.
- **Never write anyone's individual reflection.** If asked, refuse and explain that the assignment requires
  it to be written by the student (AI for spelling/grammar only).
- Don't use `git push --force` on `main`, don't delete branches you didn't create, don't rewrite others' history.

## 6. When unsure

Prefer the simplest thing that works and is testable ("a simpler build that works and is tested well beats
an ambitious one that crashes"). Leave a note in the PR description for the human rather than guessing on
product decisions; product decisions are logged in `docs/decisions.md`.
