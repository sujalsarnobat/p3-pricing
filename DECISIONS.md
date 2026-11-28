# Decisions

- Percent values are parsed with `Decimal` (int/str/Decimal accepted). A JSON number like 12.5 must reach the
  engine as a Decimal/str: the API parses request bodies with `parse_float=Decimal`.
- `spread`: remainder ties go to the last index (spec: 1000 over 3 equal lines -> 333/333/334).
- Unknown extra keys on a rule are ignored (forward compatible); known fields are strictly validated.
- `relevant_rules` returns rules the index surfaces for the cart; conditions (nth_visit, branch) are NOT filtered
  there, so a rule that fails a condition can still be reported as `condition_failed:*` in the trace.
- Facts carry `branch_id` so `conditions.branch_in` can be evaluated without touching the DB in the engine.
- An empty cart (no lines) is rejected with 422.
- Candidate `unit_indices` are ascending and `unit_savings` is aligned with them. Bogo "buy" units and bundle units
  that carry no saving still sit in the app's mask so they cannot be reused.
- Bundle: each component's pool excludes ALL units in earlier components' pools (not only the units actually used).
- Bogo different targets: the get pool excludes every unit that matches the buy target.
- Bundle saving is spread over its units by unit price with `money.spread` (ties to last unit).
- Search tie-break is evaluated per connected component when the order layer cannot apply (components are solved
  independently); with an active order layer it is evaluated globally. Both are deterministic.
- Components also join apps that share an exclusivity group or a `max_uses_per_order` rule, not only shared units.
- Node budget is shared across components in deterministic order; once spent, later components return their greedy incumbent.
- `price()` asserts the line-sum invariants before returning (an invariant bug must fail loudly, not leak a bad quote).

### M7 replay budget
New quotes persist the search node budget alongside customer facts, so replay is stable if the environment budget changes. Older M6 quotes without this field assume the original default of 20,000 nodes; quotes made with a custom M6 budget may not match.

## M8
- Duplicate redeems serialize on the original quote row; claim uniqueness uses the conditional upsert. Failed attempts roll back the tentative child quote as well as claims.
- Expired reservations can be reclaimed without a reaper; confirmation rejects expired reservations. Confirmed redemptions cannot be released. Visit month uses UTC confirmation time. Live TTL and race verification remain required.

## M9 live harness
- Existing two-replica Compose and nginx configuration retained. Run the harness from the host with Docker Compose available; database fixtures and invariant scans use `docker compose exec -T postgres psql`, avoiding a public DB port. Run on a disposable test stack, not production.
- The tiny-node-budget golden fixture is checked locally at its requested budget and via HTTP at the actual server budget; no test-only API override is added. The other 39 expected totals are checked via HTTP. TTL race is exercised by expiring the reservation timestamps in the test database, not by waiting 900 seconds.
- The harness restores the original published ruleset after each scenario but retains test quotes, versions and claims for audit. `REPORT.md` is generated only by actual runs.

## M10 benchmark and tuning
- Seeded mixed 500-rule workload and 30-line carts; dense cart is an optional second run. Open-loop scheduled requests measure latency from intended arrival, including client backlog; errors and p95 >= 50 ms fail. Reports contain actual measurements only. Local cProfile is generated on a measured miss, not a replacement for live latency.
- Compose defaults to a 500-node search budget (overridable through SEARCH_MAX_NODES), reduced from 20,000 after a local pure-engine timing check. Engine default and historical replay algorithm are unchanged; quotes store the actual budget. All 40 golden totals, expected applied rule IDs and expected truncation flags were checked at the new deployment budget (tiny-budget fixture keeps its explicit budget). A lower budget may return a suboptimal deterministic best-so-far on complex carts. Live p95 and throughput are not established until run on the target system.

## M11 refunds and documentation
- Refund endpoint is a read-only estimate from the stored quote, not a payment reversal or a cumulative returns ledger. Use the final quote ID returned by redeem if repriced. Whole-line refund equals line net. Optional quantity refunds allocate the combined line discount equally over units (ties to later units) instead of separately rounding item/order shares, preventing negative unit refunds. This can differ from actual per-unit promotion allocation.
- Decimal percentages in the existing JSON API should be sent as strings (e.g. "12.5"); FastAPI's default JSON decoding produces floats for fractional numeric literals, which the compiler rejects. The earlier note about custom Decimal parsing does not reflect the actual API implementation.
- DESIGN.md is a draft of the implemented system; revise it in your own words before submission. No live report is bundled as a substitute for an actual benchmark.

## M12 simulation
- Read-only simulation accepts exactly one ruleset source and quote selector. Drafts use version 0 without persistence; existing versions may be unpublished. Limit 200 quotes per request to bound CPU and DB work. Latest selection includes repriced children and is deterministic by timestamp then ID.
- Delta is simulated minus stored total. Historical facts and search budgets are reused; a newly introduced stateful rule may have incomplete historical eligibility data. No current facts, claims, or published pointer are changed. Truncation is reported per quote and in aggregate.
