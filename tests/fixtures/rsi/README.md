# RSI fixtures

`listing_page*.json` / `buying_page*.json` are trimmed **real** responses captured from the RSI GraphQL API on 2026-12-04
(only fields `lambda_function.py` reads). They were produced by `tests/tools/trim_fixtures.py`.
`totalCount` was edited to 20 so the two captured pages form a complete 2-page listing.

`synthetic/` files are **hand-written**, not real RSI output. They exercise null-safety paths and are not schema-validated.

Refresh: run the "Live contract" workflow manually with `capture` enabled, download the artifact, then
`python tests/tools/trim_fixtures.py <artifact dir> tests/fixtures/rsi` and update the snapshot
(`UPDATE_SNAPSHOTS=1 pytest`).
