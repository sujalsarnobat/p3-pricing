# M13 performance refinement

## Suggested addition to DECISIONS.md

## M13: bounded API pricing cache and reduced quote overhead

The first live benchmark failed (3,693/6,000 successful requests; end-to-end p95 13,979.566 ms; pricing-only p95 30.019 ms). The profile showed search and candidate generation as hot paths; the much larger end-to-end latency indicated queueing, although its exact causes were not isolated. All successful quotes reached the configured 500-node search budget.

The API now uses a bounded, per-process LRU of deterministic pricing results (default 128 entries; `PRICING_CACHE_ENTRIES=0` disables it). This deliberately deviates from PLAN.md's no cross-request memoization note. The pure engine and replay remain unchanged. The cache key contains the immutable persisted ruleset version, all ordered validated cart lines (including line IDs, quantities and prices), all Facts fields (branch, visit, month, blocked offers) and node budget. Facts are read from the database before lookup on each request; quote identity, timestamps and redemption state are never cached. The cached JSON is immutable and deserialized on each hit, so callers cannot mutate future results. Each quote is still inserted and committed independently. Concurrent misses may compute the same result twice rather than hold a lock during search. Entries for prior versions remain bounded by LRU and cannot satisfy requests for a different version. This assumes persisted version IDs are not reused within a running process.

Also enabled upstream HTTP keepalive and removed the unnecessary DB round-trip of the full INSERT result payload (only the generated timestamp is returned), and avoided recursive FastAPI conversion for already JSON-compatible quote data. No latency target, offered request rate, cart, ruleset generator, search budget, duration, or correctness checks were relaxed. The benchmark already repeats one cart; report cache hits/misses explicitly and interpret the results as repeated-cart performance, not general cold-cart throughput. Run the same benchmark with `PRICING_CACHE_ENTRIES=0` for a cold-computation comparison. Retain the previous failed report and the actual new measurements. This patch has not been validated against a live database in the authoring environment.

## Suggested addition to README.md

### M13 performance optimization

The quote API uses an optional bounded per-replica pricing-result LRU (128 entries by default). Its key includes persisted ruleset version, ordered validated cart lines, all freshly fetched facts and search budget. It caches no quote IDs or claims; each quote still gets its own committed DB row. `X-Pricing-Cache` reports HIT/MISS, and `X-Pricing-Ms` measures the cache lookup/computation. Replay uses the original pure engine. See DECISIONS.md for the trade-off against the original plan.

Run `python -m harness.load_p95` at the unchanged 200 requests/s, 30-second workload. The report includes hit/miss counts; this is a repeated-cart benchmark and is not evidence of cold-cart performance. For comparison set `PRICING_CACHE_ENTRIES=0` in the environment, recreate the apps with `docker compose up --build -d --wait`, and rerun the same benchmark. Preserve actual reports for both modes if tested. No live performance pass is claimed until measured.

## Suggested addition to DESIGN.md

### Performance refinement (M13)

A small, process-local LRU at the quote API boundary reuses deterministic price results when the complete cart, immutable ruleset version, freshly read facts and node budget match. It never reuses quote IDs, bypasses persistence or reserves claims. Replay independently computes the result. Cache misses still perform the full search; bounded capacity prevents unbounded entry growth. The repeated-cart load test reports hit rates, so its results must not be generalized to cold workloads. See DECISIONS.md for the deviation from the original no-cross-request-memoization plan.
