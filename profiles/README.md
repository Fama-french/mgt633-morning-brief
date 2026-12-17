# profiles/ — who the brief is for

One YAML file per reader. The pipeline personalizes the brief from this file, and the app's
"My profile" page edits it.

**Owner:** Lourdes (with Anna for test use). **Feeds:** report §1 (the user) and §3 (two readers in tests).

## Format

See [maya_oil_gas.yaml](maya_oil_gas.yaml). Fields:
- `profile_id`, `name`, `role`, `morning`: who they are and how their morning works (plain words; the AI reads these)
- `universe.tickers` / `universe.benchmarks`: what they follow
- `universe.test_tickers` (optional): the planted fictional tickers for this reader. Detection and the brief
  treat them like `tickers` (the model is not told they are tests); the snapshot builder ignores them, so it
  never requests real data for them. Only Maya has them (all 5 traps are hers).
- `priorities`: ordered list of what earns a top-3 spot *for this person*
- `ignore`: what they do not want to see
- `indicators`: FRED series they care about; `universe.commodities` for Maya
- `thresholds`: event rules (used in code by `pipeline/detect/`)
- `language`: brief language (default `en`; stretch: `fr`, `es`, …)

## Done when
- [ ] Both profiles reviewed by the team and, ideally, checked against a real analyst conversation (`docs/research/`)
- [ ] Tickers are real and available on Alpha Vantage (Karl confirms), and the two readers overlap somewhere (rates, or a Texas-exposed CRE name)
- [ ] `priorities` are concrete enough that Anna can write the answer key from them
