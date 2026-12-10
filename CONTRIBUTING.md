# How we work together (humans)

## The loop

1. **Pick an issue** assigned to you on GitHub (Issues tab, or `gh issue list --assignee @me`).
2. **Update main and branch:**
   ```bash
   git checkout main && git pull
   git checkout -b 12-number-checker      # <issue#>-short-name
   ```
3. **Work** (with your Claude agent — it reads `CLAUDE.md` automatically when started in this folder).
   Tell it: *"I'm working on issue #12. Read the issue and the relevant folder README, then propose a plan."*
4. **Commit and push:**
   ```bash
   git add <files>
   git commit -m "Add number checker for brief figures (#12)"
   git push -u origin 12-number-checker
   ```
5. **Open a pull request** into `main`: `gh pr create --fill`, and put `Closes #12` in the description.
6. **Merge** with "Squash and merge" once it runs. A teammate's review is welcome but not required (we agreed to work async).
7. Blocked? Say so in the **WhatsApp group** and comment on the issue. The internal deadline is **Fri Dec 18, 6 pm ET**.

## Conventions

- **Branch:** `<issue#>-short-name`. **Commits:** imperative mood, mention the issue (`(#12)`).
- **PR description:** what changed, how you tested it, and any **Contract change** (see CLAUDE.md §2).
- **Data/schema changes:** if you change a shared format, update `docs/architecture.md` in the same PR and
  ping the people whose workstream uses it.
- **Decisions:** product decisions (sector, readers, thresholds, model) go in `docs/decisions.md` with date + who.
- **Evidence:** outputs used in the report get committed (`runs/`, `tests/results/`, `costs/logs/`).

## Never

- Commit `.env`, keys, passwords, the EDGAR contact email, or screenshots showing them.
- Commit real personal data or confidential employer data.
- Put your individual reflection or contribution form in this repo.
- Force-push to `main`.

## Merge conflicts

If `git pull` or your PR reports conflicts: `git fetch origin && git merge origin/main`, fix the conflicted
files (or ask your Claude agent to resolve them and explain each choice), commit, push.
