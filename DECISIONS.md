# Decisions

- Percent values are parsed with `Decimal` (int/str/Decimal accepted). A JSON number like 12.5 must reach the
  engine as a Decimal/str: the API parses request bodies with `parse_float=Decimal`.
- `spread`: remainder ties go to the last index (spec: 1000 over 3 equal lines -> 333/333/334).
- Unknown extra keys on a rule are ignored (forward compatible); known fields are strictly validated.
- `relevant_rules` returns rules the index surfaces for the cart; conditions (nth_visit, branch) are NOT filtered
  there, so a rule that fails a condition can still be reported as `condition_failed:*` in the trace.
- Facts carry `branch_id` so `conditions.branch_in` can be evaluated without touching the DB in the engine.
- An empty cart (no lines) is rejected with 422.
