# Promotion & Pricing Engine (P3)

A Python/FastAPI service that selects promotion combinations, allocates discounts exactly in integer minor units, and stores versioned quotes in PostgreSQL. Two replicas share the database and run independent immutable rule caches. The service supports historical replay, stateful offers, redemption and refund estimates.

## Run from a clean checkout

Prerequisites: Docker Desktop (or Docker Engine with Compose v2), Python 3.12 recommended, and an available port 8080, 8081 and 8082. From the repository root:

```sh
python -m pip install -r requirements.txt
docker compose up --build -d --wait
docker compose ps
```

- Load balancer: http://localhost:8080
- Replica 1: http://localhost:8081/docs
- Replica 2: http://localhost:8082/docs
- Readiness: http://localhost:8080/readyz

The apps migrate the database and seed a ruleset automatically. If readiness fails, inspect `docker compose logs app1 app2 postgres`. The seed's example cart (two SHIRT units at 2000 each and one CAP at 1000) costs 3400 if the seed is current. Use a disposable stack for the harness; test data is retained. Compose currently does not declare a named database volume, so do not rely on data surviving stack recreation. `make down` removes volumes and is destructive.

## Example API flow

Commands below use Bash; on Windows use Swagger or the PowerShell example further down. Publish a fresh promotion:

```sh
curl -s -X POST http://localhost:8080/rulesets -H 'Content-Type: application/json' -d '{"rules":[{"id":"DEMO","type":"fixed_off","target":{"skus":["CAP"]},"amount":300,"limits":{"once_per_customer_days":30}}]}'
# Substitute the returned version in place of VERSION.
curl -s -X POST http://localhost:8080/rulesets/VERSION/publish
# Check both replicas' /readyz until they show VERSION.
curl -s -X POST http://localhost:8080/quotes -H 'Content-Type: application/json' -d '{"customer_id":"demo-1","branch_id":"b4","lines":[{"line_id":"l1","sku":"CAP","category":"accessories","unit_price":1000,"qty":1}]}'
# Substitute quote ID from the returned JSON.
curl -s http://localhost:8080/quotes/QUOTE_ID/replay
curl -s -X POST http://localhost:8080/quotes/QUOTE_ID/redeem
# Substitute redemption_id from redeem's response.
curl -s -X POST http://localhost:8080/redemptions/REDEMPTION_ID/confirm
# Use the final quote ID from redeem (may differ from original).
curl -s http://localhost:8080/quotes/FINAL_QUOTE_ID/lines/l1/refund
```

For a new customer, the example quote totals 700, replay matches and full-line refund is 700. A reservation can be released instead of confirmed via `POST /redemptions/{id}/release`. Repeating redeem on the same quote returns the existing redemption. Each quote exposes its version, result, facts and result hash.

PowerShell quick check (against whichever ruleset is current):

```powershell
$body = @{customer_id=[guid]::NewGuid().ToString();branch_id='b4';lines=@(@{line_id='l1';sku='CAP';category='accessories';unit_price=1000;qty=1})} | ConvertTo-Json -Depth 10
$q = Invoke-RestMethod -Method Post -Uri http://localhost:8080/quotes -ContentType application/json -Body $body
Invoke-RestMethod "http://localhost:8080/quotes/$($q.id)/replay"
Invoke-RestMethod "http://localhost:8080/quotes/$($q.id)/lines/l1/refund"
```

Other endpoints: `GET /rulesets/current`, `GET /rulesets/{version}`, `GET /quotes/{id}`, `GET /healthz`, `GET /readyz`. The optional refund query `?qty=1` estimates the refund for the last unit(s) of a stored line. The refund endpoint does not mutate payment or return state.

## Tests and reproducible measurements

```sh
python -m pytest -q                  # or make test
python -m harness.run_all            # or make harness
python -m harness.load_p95           # isolated benchmark, optional repeat
```

The harness checks golden cases (39 expected totals directly over HTTP, one tiny-budget case locally plus API consistency), deterministic results across both replicas, version switching and replay, claim races, latency and persisted invariants. It writes `harness/REPORT.md` and `harness/LOAD_REPORT.md` from actual runs. A failed check exits nonzero. The default load is 500 rules, 30 lines, 200 scheduled requests/s for 30 seconds; the target is end-to-end p95 below 50 ms with no errors. A miss generates a local profile when samples are available; this is not proof of a live performance pass. Report truncation and achieved throughput alongside latency.

Opt-in live integration tests (PowerShell):

```powershell
$env:LIVE_API_URL='http://localhost:8081'
$env:LIVE_API_URL_2='http://localhost:8082'
python -m pytest tests/integration -q
```

Run the harness and integration tests sequentially, not at the same time (they publish rulesets). Do not submit fabricated performance figures; include the actual reports, including any failures. Run from a clean checkout as a final check.

## Configuration

| Variable | Default / behavior |
|---|---|
| DATABASE_URL | local PostgreSQL; Compose sets the internal postgres hostname |
| REPLICA_ID | local; Compose sets app1/app2 |
| SEARCH_MAX_NODES | pure/local default 20000; Compose default 500 (override before starting) |
| CLAIM_TTL_SECONDS | app default 900; Compose currently supplies 900 |
| LIVE_API_URL / LIVE_API_URL_2 | 8081 / 8082 for harness; integration opt-in via first variable |
| LIVE_LB_URL | http://localhost:8080 |

Money values must be nonnegative integer minor units. Send fractional percent values as strings (e.g. `"12.5"`) to avoid JSON float decoding. Cart limits: 100 lines, 500 units.

## Known limitations and next steps

Canonical BOGO/bundle chunk generation is not exhaustive; the search can truncate and return a deterministic incumbent. Component-level tie-breaking is deterministic; it is not a proof of global lexicographic equivalence for every decomposed case. The 500-node deployment budget trades search quality for latency. Snapshots refresh approximately every 250 ms plus database/compile delay under healthy operation, not a hard freshness guarantee. Quote API still uses PostgreSQL to persist results; only the pricing function is I/O-free. No auth, tax, multi-currency, payments, cumulative returns ledger, persistent named volume or automatic reaper. Quantity refund estimates use equal combined discount shares, not exact historical unit-level allocations. TTL is sufficient for reclaiming expired reservations even without a reaper. The live benchmark must be measured on the target environment.

Next week: exhaustive unit-class candidate enumeration, stronger tie-break proof, stateful and dense-load optimization, explicit time windows, authentication, metrics/alerts, persistent volume and migration management, returns ledger, and simulation UI. See `DECISIONS.md` for implementation tradeoffs.

## Optional promotion simulation (M12)

`POST /simulate` compares stored quote totals with hypothetical prices using the original cart, customer facts and recorded search budget. It never publishes rules, creates quotes or reserves claims.

```powershell
$draft = @{ rules = @(); quote_ids = @($q.id) } | ConvertTo-Json -Depth 10
Invoke-RestMethod -Method Post -Uri http://localhost:8080/simulate -ContentType application/json -Body $draft
```

Supply exactly one of `rules` (inline draft, reported as version 0) or `version` (existing published or unpublished ruleset), and exactly one of `quote_ids` or `last_n` (1–200). A missing quote/version returns 404. The result includes per-quote old/new totals, delta (`new_total - old_total`), truncation flags, and aggregate counts and totals. Latest quotes are ordered by creation timestamp and ID, and include repriced children. Stored facts are intentionally not refreshed; new stateful offers may lack historical eligibility information, so this is a what-if estimate rather than a forecast. No changes are saved.
