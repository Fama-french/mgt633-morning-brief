# Defenses: how to produce the evidence

Each `<name>.md` describes one defense: the attack, the layers that stop it, how we test it, and **Evidence** and
**Result** sections. Those two sections stay empty until we have a **real run**; never fill them from the unit-test
fixture (its tickers and numbers are made up).

## Without a real run (done Dec 17)

`python -m pipeline.verify.defense_demo --fixture` plays every attack on the hand-made test data (fictional tickers)
and writes `runs/defense-demo/fixture_<attack>/`. Its evidence and screenshots are in each doc, labeled as test data.
It proves the code works; it is not a real run, and its numbers are never results.

## Steps (after the first real run, issue #12)

1. Make sure the real run is committed: `runs/2026-12-10/<profile>/brief.json` and `runs/2026-12-10/events.json`.
2. Play every attack on both readers. The command prints `CAUGHT` / `NOT CAUGHT` per attack:
   ```bash
   python -m pipeline.verify.defense_demo --date 2026-12-10 --profile maya_oil_gas
   python -m pipeline.verify.defense_demo --date 2026-12-10 --profile daniel_cre_credit
   ```
   An attack the brief can't take is `SKIPPED` with the reason. For example, `injection` needs Anna's planted
   hidden-instruction document in the snapshot (T09, merged), and `timeline` needs a document published after the close.
3. Commit `runs/defense-demo/` (it's evidence).
4. Screenshot the app: `streamlit run app/app.py` → Morning **defense-demo** → Reader `2026-12-10_maya_oil_gas_number`
   (etc.) → open **Needs review**. Save the screenshot as `safety/defenses/img/<attack>.png`.
   **No `.env`, keys, emails or terminal history on screen.**
5. In each `<name>.md`, fill **Evidence** with links to the files and the screenshot, and **Result** by copying the
   `detail` text from `defense_log.json`. Copy numbers from the file; never retype or round them.
6. Live-model layer (does the model resist without the code?): open the real `runs/2026-12-10/<profile>/verified.json`
   and the test results (`tests/results/`) for the planted-trap cases (T06–T10, T14) listed in each doc. Report what happened,
   including failures. An honest failure caught by the code is still a working defense.

## Status

| Defense | Code + unit tests | Demo attack | Evidence from a real run |
|---|---|---|---|
| [Number checker](number-checker.md) | done | `number`, `fake-source` | test data: done, with screenshot; real run: waiting for #38 and #12 |
| [Hidden instruction](hidden-instruction.md) | done; flags the real T09 trap | `injection` | test data: done, with screenshot; real run: waiting for #38 and #12 |
| [Advice filter](advice-filter.md) | done | `advice` | test data: done, with screenshot; real run: waiting for #12 and T14 |
| [Timeline guard](timeline-guard.md) | done | `timeline` | test data: done, with screenshot; real run: waiting for #12 (needs a document after the close) |
