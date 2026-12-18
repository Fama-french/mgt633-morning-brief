# Video script (#27) — ≤ 5:00

Built from the signed shot list below and Charles's already-rehearsed defense segment
([safety/defenses/video-demo.md](../safety/defenses/video-demo.md)). My segment (0:00–0:30) is scripted in full.
Leo/Anna/Karl: fill your segment's **[FILL]** markers with the real numbers from your own evidence once they
exist — never retype a number from memory, read it from the file named next to it.

## Signature moment
**Same morning, two readers, two different top-3s.**

## Full script

| Time | Who | On screen | Say |
|---|---|---|---|
| 0:00–0:30 | Lourdes | Title card: Maya (oil & gas) and Daniel (CRE credit) | "Maya and Daniel are buy-side analysts. A real analyst we interviewed this week scans the market thirty to forty-five minutes a day before her 8:30 meeting — ninety minutes in earnings season. Bloomberg costs about thirty-two thousand dollars a year and still floods her with generic alerts. Asking ChatGPT directly is cheap, but nothing checks its numbers, and nothing stops it from giving her a trade call. Morning Brief is built to close that gap." |
| 0:30–1:45 | Leo | Terminal: `python -m pipeline.run_morning --date 2026-12-10 --profile all`, then the app, Morning 2026-12-10, Reader maya_oil_gas | **[FILL — Leo]** Run live or narrate a rehearsed run on the real 12-10 snapshot; open Maya's brief; click one source link to show it resolves to the real document (app #13 feature). Name the actual top-1 headline and its source, read from `runs/2026-12-10/maya_oil_gas/verified.json`. |
| 1:45–2:15 | Leo | Same app, switch Reader to daniel_cre_credit, same Morning | **[FILL — Leo]** Same morning, Daniel's top 3 — name what's different and why (the signature moment). Read the actual headline from `runs/2026-12-10/daniel_cre_credit/verified.json`; don't paraphrase from memory. |
| 2:15–3:00 | Charles | Rehearsed; see [video-demo.md](../safety/defenses/video-demo.md) for the exact shots | Rehearsed script, 89 words, fits in ~35 s. Primary: the number checker on the real run. Fallback (if no real run by recording time): the fixture demo, already rehearsed end to end ([log](../tests/results/2026-12-17_video-demo-rehearsal.txt)). |
| 3:00–3:40 | Anna | Test results table (§3 appendix) | **[FILL — Anna]** Name one specific trap case (T06–T10) that failed or needed a prompt fix, the expected vs. got values, and why — read from `tests/results/<label>.txt`, never estimated. Honesty here matters more than a clean scoreboard. |
| 3:40–4:15 | Karl | Cost table (§4 / `costs/tables/`) | **[FILL — Karl]** Real cost per brief (tokens from `costs/logs/runs.jsonl`), cost at 10,000 briefs/month, vs. the ~45-minute analyst-time baseline (D12, confirmed by the Dec 17 interview). |
| 4:15–4:45 | Leo | Limits slide (§7) | **[FILL — Leo]** What it must never do (no trade calls, no later news explaining an earlier move); the two concrete gaps the Dec 17 analyst named — ranking by portfolio exposure, competitor/consensus coverage — as next month's build. |

## Checklist before recording
- [ ] No `.env`, keys, emails or terminal history with secrets on screen
- [ ] Use the frozen snapshot so every number shown matches the report
- [ ] Each **[FILL]** segment rehearsed once, out loud, under its time budget, before the real take
- [ ] Final file ≤ 5:00, uploaded where Canvas accepts it

## Recording order (today)
Charles's segment is ready now (rehearsed, two takes recorded if needed as a true/fallback pair). Record mine
(0:00–0:30) any time — it doesn't depend on the real run. Leo/Anna/Karl: as soon as your real numbers exist,
rehearse your line once against this script, then we record in one pass end to end so the cuts match the
timestamps above.
