# profiles/ — who the brief is for

One YAML file per reader. The pipeline personalizes the brief from this file, and the app's
"My profile" page edits it.

**Owner:** Lodes (with Anna for test use). **Feeds:** report §1 (the user) and §3 (two readers in tests).

## Format

See [maya_regional_banks.yaml](maya_regional_banks.yaml). Fields:
- `profile_id`, `name`, `role`, `morning`: who they are and how their morning works (plain words; the AI reads these)
- `universe.tickers` / `universe.benchmarks`: what they follow
- `priorities`: ordered list of what earns a top-3 spot *for this person*
- `ignore`: what they do not want to see
- `indicators`: FRED series they care about
- `thresholds`: event rules (used in code by `pipeline/detect/`)
- `language`: brief language (default `en`; stretch: `fr`, `es`, …)

## Done when
- [ ] Both profiles reviewed by the team and, ideally, checked against a real analyst conversation (`docs/research/`)
- [ ] Tickers are real and available on Alpha Vantage (Carl confirms), and both profiles share some tickers
- [ ] `priorities` are concrete enough that Anna can write the answer key from them
