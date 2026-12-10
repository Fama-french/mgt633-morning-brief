# Video: the defense segment (2:15–3:00, Charles)

**Proposed:** the [number checker](number-checker.md). It's the professor's suggested demo, it's deterministic (it works
the same in every take), and it shows the core idea: rules in code, not just in the prompt.
**Backup:** the [hidden instruction](hidden-instruction.md), if the real run shows the model ignoring the planted
article (a stronger story, but it depends on the model's behavior on the day).

## Before recording (rehearsed run)
- [ ] The real 12-10 run is committed (#12), and you ran it yourself (#28)
- [ ] `python -m pipeline.verify.defense_demo --date 2026-12-10 --profile maya_oil_gas --attack number` prints `CAUGHT`
- [ ] Open `runs/defense-demo/2026-12-10_maya_oil_gas_number/defense_log.json` and note `change.before`,
      `change.after` and the `numbers` detail. Read these from the file on screen; don't retype them
- [ ] App open at Morning **2026-12-10**, Reader **maya_oil_gas** (the real brief), in a second tab Morning
      **defense-demo**, Reader **2026-12-10_maya_oil_gas_number**
- [ ] No `.env`, keys, emails or terminal history on screen; terminal cleared; large font
- [ ] One full rehearsal under 45 seconds

## Shots and voiceover (≈ 110 words)

| Time | On screen | Say |
|---|---|---|
| 2:15 | The real brief, item 1, the figure in the first fact | "Language models miscopy numbers, and a wrong price looks just as confident as a right one. So we never trust a number because the AI wrote it." |
| 2:25 | Terminal: the demo command and its `CAUGHT` line | "Here we deliberately swap two digits in one figure, [before] becomes [after], in both the number and the sentence, so the text still looks consistent." |
| 2:35 | App, defense-demo: the item is gone from the brief; open **Needs review** | "The verifier looks the number up in the frozen data, sees it doesn't match, and pulls the item out of the brief." |
| 2:45 | Zoom on the red reason line | "It lands here, with the reason, for a person to decide. Every other item is published as before." |
| 2:55 | Back to the brief | "The rule lives in code, not just in the prompt." |

Say clearly that the change was made on purpose: we're showing the check, not pretending the model made this mistake.
