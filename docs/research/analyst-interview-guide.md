# Interview guide: Charles's analyst friend (issue #19, decision B3)

**Who runs it:** Charles (contact), Lourdes (notes into report §1). **When:** before **Wed Dec 16**, once the first real
brief exists (#12). **Length:** about 25 minutes, call or in person. **Why:** evidence for the "makes a difference" tier.
A real analyst's morning and their rating of one brief.

## Rules (read before the call)
- **Anonymous.** No name, no employer, no client or deal details in the repo. Describe them by role only, e.g.
  "credit analyst at a mid-size asset manager, ~5 years' experience".
- **Public or made-up data only.** Show them a brief built from our public snapshot. Don't ask about anything
  confidential at their firm; if they start, steer back.
- **Their words, not ours.** Quote only what they said, with their OK. Never round or "improve" a number they give
  (e.g. minutes spent each morning); write it exactly as said, and say if it's a rough estimate.
- **Consent line to read out:** "This is for a class project. I'll take notes without your name or your firm's
  name, and I may quote you anonymously in our report. Is that OK?"

## Before the call
- [ ] Pick the reader closest to their job: Maya (oil & gas) or Daniel (CRE credit)
- [ ] Have the app open on the real 12-10 run for that reader (`streamlit run app/app.py`), or a screenshot/PDF of it
- [ ] Have the autonomy table from [safety/README.md](../../safety/README.md) ready to show

## Part 1: their morning (10 min)
1. Walk me through your morning before your first meeting. When do you start, and when do you have to be ready?
2. **How many minutes is your morning scan, on a normal day?** (Write the number exactly as said. Karl needs it for
   the cost comparison: our signed assumption is 45 min, D12.)
3. What do you check first? Which tools or sources (terminal, alerts, EDGAR, email, news)? Roughly what do they cost?
4. What have you missed before that hurt, and why did you miss it?
5. For thinly covered names, where does the signal come from: filings, price moves, news?
6. What earns a spot in your "top 3 to raise at the meeting"? What's noise?
7. Would you trust a number you didn't check yourself? What would make you trust it?

## Part 2: rate one brief (10 min)
Show the brief. Let them read it for 2 minutes without help, then ask:

| Question | Answer (their words) |
|---|---|
| Useful for your morning? (1 = not at all, 5 = very) | |
| Is the top 3 the right top 3 for this reader? What would you swap? | |
| Did you spot anything wrong or misleading? | |
| Are facts and interpretation clearly separated? Do the source links help? | |
| Which item would you act on, and what would you check first? | |
| Are the "what I'd check next" lines useful? | |
| How much of your morning scan could this replace, if any? (exactly as said) | |
| What's missing? | |
| Would you use it? Would your firm pay for something like it? | |

## Part 3: autonomy (5 min)
Show the "alone / a person approves / never" table.
1. Would you move anything between the columns?
2. Is there anything you'd **never** let an AI do in your job that we haven't listed?
3. Does a "Needs review" section make you trust the brief more or less?

## After the call (within 24 h)
- [ ] Anonymized notes → `docs/research/analyst-interviews.md` (date, format, length, role, answers to Part 1 and 3)
- [ ] Ratings and quotes → `docs/research/sample-rating.md` (which brief: the file path in `runs/`, the table from Part 2)
- [ ] Morning-scan minutes → tell Karl (cost model, #16) and comment on #19
- [ ] Anything that changes the autonomy lines → tell Charles (report §5); anything about the user → Lourdes (report §1)
