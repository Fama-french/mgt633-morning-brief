# Assignment summary & checklist

Source: *MGT 633 Final project – assignment.docx* + professor's reply to our idea paragraph. Path C.

## Due: Fri Dec 18, 2026, 11:59 pm ET

### Team submission (one person on Canvas)
- [ ] **Video ≤ 5 min**: screen recording with voice: one real run start to finish, **one test it fails**, **one defense working**. No keys on screen.
- [ ] **Report PDF, ~2,000–3,000 words + appendix**, written for a smart manager who has never seen the build. Sections = the 7 items below, plus "Who did what & how we used AI".
- [ ] **Appendix**: full test table, token counts/screenshots, key instructions (CLAUDE.md, system prompt).
- [ ] **Build zip** with README (what each file is, how to run it). **No keys, passwords or personal info.**
- [ ] **Launch plan** (Path C requirement): hosting, user accounts, where the key lives, monitoring, monthly bill.
- [ ] Say which of the 3 "AI inside the app" options we used and why (ours: behind the scenes).

### Individual (each person, NOT in this repo)
- [ ] Contribution form: split 100 points + one sentence each.
- [ ] Reflection 300–400 words, **own words** (AI only for spelling/grammar), confirm you ran the build yourself.

## The 7 items (= report sections = grading)

| # | Item | Pts | Minimum evidence | Owner |
|---|---|---|---|---|
| 1 | User, job & what's new | 15 | Real person/problem; what exists (Bloomberg, Yahoo, Seeking Alpha, ChatGPT/Perplexity); how we differ | Lourdes |
| 2 | It works | 20 | One real run start→finish on a realistic case (video + `runs/`) | Leo |
| 3 | Is it any good? | 20 | **≥20 cases, answer key written first, ≥5 designed to fail**; results table expected/got/pass; **one change measured before & after** | Anna |
| 4 | What it costs | 10 | **Real token counts**; cost per use; **cost per correct answer**; cost at 100 and 10,000 uses/month; vs. today's cost; model choice & why | Karl |
| 5 | How much on its own? | 10 | Alone / approve / never; rules in code vs words; **≥1 defense shown working** | Charles |
| 6 | Beyond the user | 5 | Who gains/loses: analysts, junior staff, small firms, other countries, languages; debate motion stance | Lourdes |
| 7 | Limits & next steps | (in 10 for report) | What doesn't work; next month's build | Leo |
| – | Video & report quality | 10 | Clear, honest, numbers match the build | All |

**Claims without evidence get at most half the points.**

## Tiers
- *It works*: baseline. *It's clever*: new spin, measured costs, real tests, working defense.
- **It makes a difference**: a real person tried it, or measured vs how the job is done today, plus cost for a whole org.
- **Our signed target: "It works"**, plus Charles's analyst friend trying it as a cheap bonus.

## Professor's feedback → where we handle it

| Feedback | Where |
|---|---|
| Design around **one analyst's morning**; what earns a top-3 spot | `docs/vision.md`, `profiles/` |
| **One industry + one event type** first | D2 in `decisions.md` |
| Trade rec → **"question worth investigating"**; never recommend a trade/price target | `pipeline/verify/` advice check, `safety/` |
| **Keep time straight** (Tue drop, Wed filing) | timeline check + test case |
| **Lock a morning, two readers**, write expected items first; use **recent** mornings; tell it not to browse (without saying it's a test) | `tests/answer_key/`, D4, no web tools in `llm.py` |
| **Plant traps**: split, dividend, disagreeing sources, recycled story, rumor vs filing | `data/snapshots/*/planted/`, test cases |
| **Check every number in code** (good demo defense) | `pipeline/verify/checks.py` numbers check |
| Say more on **what already exists** | `docs/research/`, report §1 |
| "Opaque" → lean into thin coverage / other languages | vision §2; stretch: second language |
| Behind-the-scenes fits; **cache downloads** (Alpha Vantage limits) | D1, `data/` snapshots |
