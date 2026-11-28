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
