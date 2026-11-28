# Design — Promotion & Pricing Engine

<!-- Draft: review and rewrite in your own words before submitting. -->

## 1. The hard core

The difficult parts are choosing the best non-overlapping promotions (weighted set packing), making pricing independent of storage, coordinating single-use offers across replicas, and distributing discounts without losing minor units to rounding. The design uses bounded branch-and-bound, immutable rule snapshots, a conditional PostgreSQL upsert and largest-remainder allocation, respectively.

## 2. Assumptions

One currency; integer minor units; percentages in basis points. Cart units are distinguishable by deterministic identifiers, and grouped rules use canonical candidate chunking. A group cannot span item and order layers. Thresholds are evaluated after item discounts and before order discounts. Monthly visit facts use UTC server time; confirmed redemptions count as visits. Quote creation does not reserve offers.

## 3. Components

```text
                  Clients
                     |
                nginx :8080
                /          \
       app1 :8081          app2 :8082
       API + cache         API + cache
       pure engine         pure engine
                \          /
                 PostgreSQL 16
```

API handlers validate inputs, capture one cached ruleset, fetch customer facts where needed, run the pure engine and persist the quote. The engine itself does no I/O. Each app process has its own compiled snapshot and historical cache.

## 4. Data model

- `rule_sets`: versioned rule payloads and checksums; payloads are immutable.
- `ruleset_pointer`: single row referencing the active version.
- `quotes`: original cart, facts, version, result, hash and total; optional parent links repriced quotes.
- `customer_visits`: customer/month primary key and confirmed visit count.
- `redemptions`: quote ID unique, final quote, status and reservation expiry.
- `claims`: customer/offer primary key, owner redemption, status and timestamps; this key serializes competing claims.

## 5. Consistency and concurrency

Publishing changes the pointer and sends a notification in one database transaction. Each replica compiles a new snapshot before replacing its current reference. LISTEN/NOTIFY plus a 250 ms poll timeout gives approximate freshness in healthy conditions; DB delay and compilation can extend it. Individual quotes never mix snapshots. Replay uses the stored inputs, version and search budget, and compares canonical SHA-256 result hashes.

Redemption locks the original quote row for idempotency. A conditional `INSERT ... ON CONFLICT ... DO UPDATE ... WHERE` reserves each offer if it is free, released or expired. Competing writers serialize on the customer/offer key and recheck eligibility. If a claim is lost, the transaction rolls back and the quote is repriced under its original version with the lost offer blocked. Confirm checks ownership and expiry, then confirms claims and increments visits in one transaction. Release frees reserved claims; expired reservations can also be reclaimed without a background job.

## 6. Search and allocation

Compile rules into SKU/category indexes. Expand cart quantities to units and generate positive-saving candidates, using masks to reject overlapping units. Branch-and-bound compares the combined item and order savings. The upper bound sums per-unused-unit maximum rounded-up saving densities and the order discount at the current net; the latter cannot grow as net falls. Strict inequality pruning preserves equal-score alternatives. Priority, rule ID and unit indices provide deterministic ties. Connected components reduce work when the order layer cannot apply; shared groups and usage limits connect candidates too. The node budget stops search deterministically with a feasible incumbent and a truncation flag. Greedy alone cannot handle cases where a large candidate displaces multiple smaller candidates whose sum wins, or where item discounts destroy a threshold offer.

Largest remainder allocates the order discount by each line's net amount, ties to the later line. For 1000 across three equal lines the result is 333,333,334. Line and total sums are checked in the engine. A whole-line refund reads the original net; optional quantity estimates spread the combined line discount evenly with the same remainder policy.

## 7. Failure handling

A failed publish rolls back; a replica retains its old snapshot on refresh failure. Database unavailability produces 503 where DB access is required. Abandoned reservations become reclaimable after TTL or explicit release. Duplicate redeem/confirm requests return existing state, while expired or lost claims cannot confirm. A truncated search remains valid, but may be suboptimal. A stored quote's version and facts make replay independent of current customer eligibility. Refund estimates do not issue money or track earlier returns.

## 8. Scope limits and remaining risks

The search is optimal over generated candidates when not truncated for the tested total objective, not over all possible BOGO/bundle combinations. Canonical chunking excludes some possible matches; component-local tie-breaking is deterministic but not independently proven equivalent to every global tie case. Compose uses 500 nodes to limit latency; this can reduce savings for complex carts. Actual end-to-end p95, throughput and race behavior must be verified on the live stack. No authentication, time-window promotions, tax, multi-currency, item-level double stacking, cumulative returns ledger, persistent named database volume, or automatic reaper. Next steps are exhaustive class-level candidates, stronger tie-break verification, live profiling, operational hardening and metrics.

## 9. Optional simulation

The read-only simulation endpoint loads up to 200 historical quotes, compiles a draft (or loads an existing immutable version), and runs the pure engine with each quote’s stored facts and search budget. The aggregate sums the simulated minus original totals; truncation is reported. New offer eligibility cannot be reconstructed from facts that were never captured, and no rule is published or claim reserved by simulation.
