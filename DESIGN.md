# Design (write in your own words)

## 1. Assumptions
## 2. The hard core
1. Best-price stacking is weighted set packing over cart units -> branch-and-bound with a node budget.
2. Pricing never blocks on the DB -> immutable in-memory compiled rule snapshots.
3. Once-per-30-days claim is reserved at redemption, one atomic SQL upsert; release + TTL for abandoned orders.
4. Exact spread of order-level discounts: largest remainder, ties to last line.
## 3. Component diagram
## 4. Data model
## 5. Consistency model
## 6. Search design
## 7. Failure modes
## 8. Left out on purpose + remaining risk
