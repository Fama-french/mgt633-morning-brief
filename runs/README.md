# runs/ — outputs of real pipeline runs (our evidence)

Written by `python -m pipeline.run_morning`. **Commit the runs you cite in the report or video.**

```
runs/<date>/events.json
runs/<date>/<profile_id>/prompt.txt         exact text sent to Claude
runs/<date>/<profile_id>/raw_reply.txt      the model's reply exactly as received
runs/<date>/<profile_id>/brief.json         parsed + schema-checked reply (Contract 3)
runs/<date>/<profile_id>/verified.json      after checks (Contract 4)
runs/<date>/<profile_id>/run_log.json       tokens, cost, model, duration (Contract 5)
runs/<date>/<profile_id>/review_decisions.json   approvals from the app's review queue
runs/sample/                                hand-made example output so the app can be built before the pipeline works
runs/defense-demo/<date>_<profile>_<attack>/   a real brief with ONE item attacked on purpose, then verified
                                            (python -m pipeline.verify.defense_demo; evidence for safety/defenses/)
runs/defense-demo/fixture_<attack>/          the same on hand-made test data (--fixture); labeled, never results
```

Never edit a run's output by hand (except `sample/`). `defense-demo/` is written by a script, never by hand. If a run is bad, run again; the log keeps both.
