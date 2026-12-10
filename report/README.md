# report/ — the PDF (≈2,000–3,000 words + appendix)

Write for **a smart manager who has never seen the build**. One markdown file per section, assembled into
one PDF on Dec 17 (Leo). Each section links to its evidence in the repo.

| File | Section | Owner | Target words |
|---|---|---|---|
| `01-user-and-job.md` | The user, the job, what exists, what's new | Lourdes | 400 |
| `02-it-works.md` | One real run start to finish (screenshots from `runs/`) + how the AI lives in the app + launch plan | Leo | 400 |
| `03-is-it-any-good.md` | Answer key, ≥20 cases, results table summary, failures, before/after change | Anna | 500 |
| `04-what-it-costs.md` | Real tokens, cost/use, cost/correct answer, 100 & 10k/month, vs today, model choice | Karl | 350 |
| `05-autonomy-and-safety.md` | Alone/approve/never, code vs words, defenses shown | Charles | 350 |
| `06-beyond-the-user.md` | Who gains/loses; debate motion stance | Lourdes | 250 |
| `07-limits-and-next-steps.md` | What doesn't work; next month | Leo | 200 |
| `08-team-and-ai-use.md` | Who did what; which AI tools for what | Leo (input from all) | 150 |
| `appendix.md` | Full test table, token logs/screenshots, CLAUDE.md + system prompt | Anna + Karl + Leo | – |

## Rules
- **Every number links to a file** in `runs/`, `tests/results/` or `costs/tables/`. No number without a source.
- Claims without evidence earn half credit. Prefer a table or screenshot over a paragraph.
- AI can draft; **you are responsible for every word and number.**
- Build: `pandoc report/0*.md report/appendix.md -o report/MorningBrief_Report.pdf` (or paste into Google Docs/Word → PDF).
