# P3 — Promotion & Pricing Engine: Full Implementation Plan

Deadline: **Nov 28, 2026, 11:00 PM IST**. Zip name: `YourFullName_P3.zip`. Email: hr.india@aptos.com.

---

## 0. How to use this file

1. Create a GitHub repo today. Commit this file as `PLAN.md` (first commit). Then **commit at least every 2 hours**. Commit history is evidence.
2. Paste Section 1 into Codex as the master prompt and attach this whole file as context. Have Codex work milestone by milestone (Section 14). Make it run the tests and commit after each milestone.
3. **You must be able to explain every line.** After each milestone, read the diff and ask Codex "why" about anything you don't follow. The panel will ask.
4. **`DESIGN.md` must be your own words.** Section 15 gives the outline and facts. Rewrite it in your own voice. Do not paste it.
5. Priority tags: **[L1]** pass bar (must), **[L2]** strong (should), **[L3]** stretch (only if time remains). Pass = 60+ with every L1 item met. **An invariant broken in the live harness is an automatic fail**, so correctness beats features.
6. If time gets short, cut in this order: L3 simulation → refund-by-qty → reaper job → nginx. Never cut: golden carts, determinism, exact spread, atomic publish, redemption race test, p95 report, design doc, README.

---

## 1. Master prompt for Codex (copy-paste)

```
You are implementing the project described in PLAN.md (attached) exactly as specified.
Rules:
- Language/stack: Python 3.12, FastAPI, psycopg 3 (+ psycopg_pool), PostgreSQL 16, pytest, hypothesis, nginx, Docker Compose.
- ALL money is integer minor units. Never use float for money. Percentages are converted to integer basis points (bps) with Decimal.
- The pricing function must be PURE and deterministic: no DB, no clock, no randomness, no dict-order dependence.
- Work milestone by milestone in PLAN.md Section 14. After each milestone: run the tests, fix failures, then `git commit` with the suggested message. Do not start the next milestone with red tests.
- Do not invent features outside PLAN.md. If the spec is ambiguous or you must deviate, write the decision (and why) in DECISIONS.md.
- Keep modules small, no dead abstractions, no unused code. Add tests aimed at risk (concurrency, rounding, determinism, search correctness), not only happy paths.
- Everything under harness/ is separate from app code and must run against the live docker compose stack.
- Finish with: `docker compose up --build` works from a clean checkout; `make test` and `make harness` pass; README.md and DESIGN.md exist.
Start with Milestone M0.
```

---

## 2. Scope and Definition of Done

**Hard core (name these first in the design doc, before coding):**
1. Best-price stacking = weighted set packing over cart units → **branch-and-bound** with node budget.
2. Pricing never blocks on the DB → compiled, indexed, in-memory immutable rule snapshots.
3. Once-per-30-days claim is reserved at **redemption** (not quote) with one atomic SQL upsert; abandoned orders release it (explicit release + TTL).
4. Exact spread of order-level discounts: largest remainder, ties to last line.

**Definition of done (from the problem statement) mapped to harness checks:**

| DoD item | Harness script |
|---|---|
| All 40 golden carts correct, incl. 8 where greedy is wrong | `harness/golden_run.py` |
| Same cart ×1000 → identical total and trace | `harness/determinism.py` |
| Publish new version mid-load; no quote mixes versions; replay 200 old quotes matches | `harness/publish_mid_load.py` |
| For every quote, line discounts sum exactly to total discount | `harness/invariants.py` (runs against DB) |
| 200 concurrent once-per-30 redemptions, one customer, two replicas → exactly one succeeds | `harness/redeem_race.py` |
| Load p95 < 50 ms (30-line cart, 500 rules, 200 rps); else profile + fix | `harness/load_p95.py` |

---

## 3. Architecture

```
            +-----------+
 clients -> |   nginx   | :8080 (round robin)
            +-----+-----+
          +-------+--------+
          v                v
   +-------------+   +-------------+       (also exposed directly on
   | app replica |   | app replica |        :8081 and :8082 for harness)
   |  app1       |   |  app2       |
   | - API       |   | - API       |
   | - RuleSet   |   | - RuleSet   |
   |   cache     |   |   cache     |
   | - pure      |   | - pure      |
   |   engine    |   |   engine    |
   +------+------+   +------+------+
          \                /
           v              v
         +------------------+
         |   PostgreSQL 16  |  rule_sets, ruleset_pointer, quotes,
         +------------------+  claims, redemptions, customer_visits
```

**Consistency model (state this on purpose in the design doc):**
- Rule sets: immutable rows; "current" is a single-row pointer updated in one transaction → atomic publish. Replicas cache the pointer; refresh via LISTEN/NOTIFY + 250 ms poll fallback. **A quote uses exactly one snapshot object**, so versions never mix. Cross-replica staleness is bounded (~250 ms) and documented; every quote records the version it used.
- Pricing: pure function of (cart, snapshot, facts). Quoting is read-only wrt business state.
- Redemption claims: **strongly consistent** through a single Postgres row per (customer, offer) and one atomic `INSERT … ON CONFLICT DO UPDATE … WHERE` (READ COMMITTED is enough because the conflicting writer blocks on the row lock and re-evaluates the WHERE).

### Repo layout
```
.
├── PLAN.md  DESIGN.md  README.md  DECISIONS.md  Makefile
├── docker-compose.yml  Dockerfile  nginx.conf  requirements.txt
├── seed/ruleset_v1.json
├── app/
│   ├── main.py            # FastAPI app factory, lifespan, routes wiring
│   ├── config.py          # env settings
│   ├── api/               # quotes.py rulesets.py redemptions.py health.py schemas.py
│   ├── engine/            # pure, no I/O
│   │   ├── money.py       # bps conversion, half-up percent, spread()
│   │   ├── model.py       # dataclasses: Rule, Unit, App, Cart, Facts, Result
│   │   ├── compile.py     # validate + index rules -> CompiledRuleSet
│   │   ├── candidates.py  # rule -> applications over units
│   │   ├── search.py      # branch-and-bound + components
│   │   ├── order_layer.py # threshold/nth-visit order-level discounts
│   │   ├── price.py       # price(cart, ruleset, facts) -> Result (the pure entrypoint)
│   │   └── trace.py       # applied/rejected reasons
│   ├── store/             # db.py (pool, migrate) rulesets.py quotes.py claims.py facts.py
│   └── ruleset_cache.py   # snapshot cache + refresher thread
├── tests/
│   ├── unit/ (money, spread, candidates, search, order_layer, compile)
│   ├── property/ (spread_hypothesis, search_vs_oracle, determinism)
│   ├── golden/ carts.json + test_golden.py
│   └── integration/ (claims_race, publish_atomic, replay) # use real Postgres
└── harness/
    ├── gen_ruleset.py gen_carts.py oracle.py golden_run.py determinism.py
    ├── publish_mid_load.py redeem_race.py invariants.py load_p95.py
    └── run_all.sh  # writes harness/REPORT.md
```

---

## 4. Rule language (JSON)

All money = integer minor units. Percent is written as a number or string with ≤2 decimals (e.g. `40`, `"12.5"`) and converted to **bps** (`40` → 4000) at compile time using `Decimal`. Reject any float money field.

**Common fields (every rule):**
```json
{ "id": "Y", "type": "percent_off", "priority": 5, "group": null,
  "max_uses_per_order": null,
  "conditions": { "nth_visit": {"n": 3, "mode": "eq"}, "branch_in": ["b4","b9"] },
  "limits": { "once_per_customer_days": 30 } }
```
- `priority`: integer, **higher wins** ties.
- `group`: exclusivity group name or `null`. **At most one rule per group may apply per order** (that rule may apply several times, e.g. on both shirts). A group may not span item-level and order-level rules (validator rejects it).
- `conditions.nth_visit`: `mode: "eq"` (visit number == n) or `"every"` (visit_number % n == 0). Visit number comes from `facts` (below).
- `limits.once_per_customer_days`: the rule's `id` is the **offer id**; a customer may redeem it once per N days.

**Targets:** `{"skus":["SHIRT"]}`, `{"categories":["apparel"]}`, or `{"any":true}`.

**Types:**

| type | extra fields | layer | saving |
|---|---|---|---|
| `percent_off` | `target`, `percent` | item | per unit: `(price*bps + 5000)//10000` (half-up) |
| `fixed_off` | `target`, `amount` | item | per unit: `min(amount, price)` |
| `bogo` | `buy:{target,qty}`, `get:{target,qty}` ("cheapest free") | item | sum of price of the free units |
| `bundle` | `components:[{target,qty}]`, `price` | item | `sum(unit prices) − price`, only if > 0 |
| `order_threshold` | `min_spend`, and `percent` **or** `amount` | order | on net subtotal after item discounts |

Nth-visit as a rule: `order_threshold` with `min_spend: 0` + `conditions.nth_visit`. Once-per-30-days as a rule: any rule with `limits`.

Compile-time validation (collect all errors, return 422): unique ids, known types, qty ≥ 1, `bps` 0–10000, non-negative money ints, group not spanning layers, percent ≤ 100.

---

## 5. Engine algorithms (pure, in `app/engine`)

### 5.1 Cart → units
Input lines: `{line_id, sku, category, unit_price, qty}`. Expand into units in line order. Unit id = `f"{sku}#{n}"` with `n` counting per sku from 1 across lines. Keep `unit.index` (global int), `unit.line_idx`, `unit.price`. Limits: ≤ 100 lines, ≤ 500 units (else 422).

### 5.2 Candidate applications (`candidates.py`)
An **App** = `(rule_id, priority, group, unit_indices: tuple, mask: int bitmask, saving: int, unit_savings: tuple[int], key)`. Drop apps with `saving <= 0`. `unit_savings` sums exactly to `saving` (needed for line allocation).

- **percent_off / fixed_off:** one App **per matching unit**.
- **bogo, same target** (`buy.target == get.target`): pool = matching units sorted by (price desc, index asc). Chunk size = `buy.qty + get.qty`. App *k* = chunk *k*; the **last `get.qty` units of the chunk are free**. Only full chunks.
- **bogo, different targets:** buy pool sorted (price desc, index asc); get pool = matching units not in the buy pool, sorted (price asc, index asc). App *k* = buy slice *k* (size `buy.qty`) + get slice *k* (size `get.qty`, the cheapest ones are free). Number of apps = `min(len(buy)//bq, len(get)//gq)`.
- **bundle:** for each component in listed order build a pool (price desc, index asc), removing units already claimed by earlier components. App *k* takes the *k*-th slice of every component. `saving = sum(prices) − bundle.price`; distribute with `spread(saving, weights=unit prices)`.

> Honest scope statement for the design doc: the search is **optimal over the generated candidate set**. Candidate generation is exhaustive for single-unit rules and canonical (deterministic chunking) for group rules. Tests cross-check the search against a brute-force oracle over the same candidate set, and golden carts are hand-verified. Exhaustive unit-class enumeration is listed under "left out".

Candidate sort key (global order used everywhere): `(−saving, −priority, rule_id, unit_indices)`.

### 5.3 Search (`search.py`) — branch-and-bound set packing
Constraints:
- Apps in a selection must have disjoint masks.
- Per **group**: all selected apps in that group belong to the same rule (`group → rule_id` map).
- Per rule: count ≤ `max_uses_per_order` if set.

Objective (total saving) = `item_saving + order_layer_discount(net)` where `net = gross − item_saving`.

Pseudo-code:
```python
def search(apps, order_rules_eval, gross, max_nodes):
    maxdens[u] = max over apps containing u of ceil(app.saving / len(app.units))  # valid upper bound
    best = greedy_incumbent(apps)                 # sorted order, take if feasible
    nodes = 0; truncated = False
    def dfs(i, mask, item_saving, groups, counts, chosen):
        nonlocal best, nodes, truncated
        if truncated: return
        nodes += 1
        if nodes > max_nodes: truncated = True; return
        if i == len(apps):
            total = item_saving + order_discount(gross - item_saving)
            cand = (total, chosen)
            if better(cand, best): best = cand      # better = higher total, then smaller tie key
            return
        # upper bound: remaining unit density bound + order bound at current net
        ub = item_saving + sum(maxdens[u] for u in unused_units(mask)) \
             + order_discount(gross - item_saving)   # order discount is monotone in net, net only falls
        if ub < best.total: return                   # STRICT < so ties are still explored
        a = apps[i]
        if feasible(a, mask, groups, counts):
            dfs(i+1, mask|a.mask, item_saving+a.saving, groups+, counts+, chosen+[a])
        dfs(i+1, mask, item_saving, groups, counts, chosen)
```
Notes:
- The density bound is valid because each app's saving can be split equally across its units, so total saving ≤ Σ over used units of that unit's best density ≤ Σ over unused units.
- Order bound valid because `order_discount(net)` is non-decreasing in net and net only decreases when apps are added.
- **Deterministic tie-break:** among equal totals, compare `sorted([(−priority, rule_id, unit_indices) for each applied app])` lexicographically; the **smaller** list wins (higher priority first, then lower rule id). Include the order-layer applied rules `(−priority, rule_id, ())` in the key too.
- **Node budget** `SEARCH_MAX_NODES` (default 20,000). Count is deterministic, so truncation is deterministic. If truncated, return the best found so far and set `trace.search.truncated = true` (documented fallback = greedy incumbent or better).
- **Decomposition (big speed win):** if there are no active order-level rules, build a union-find over (units ∪ group names) connected by apps; solve each connected component independently and sum. Exactness is preserved. If order rules exist, solve globally (they couple components through `net`).
- Memoise nothing across requests (keeps purity simple); profile if p95 is missed.

### 5.4 Order layer (`order_layer.py`)
`order_discount(net)`:
1. Eligible order rules: conditions pass (facts), not blocked by once-per, `min_spend <= net`.
2. Discount per rule: percent → `(net*bps+5000)//10000`; fixed → `min(amount, net)`.
3. Per group keep only the best rule (max discount, then higher priority, then lower id); ungrouped rules are independent and stack additively.
4. Cap the sum at `net`. Return the total and the list of applied rules with their savings.
Each rule's threshold is checked against the net **after item discounts, before order discounts** (state this in the docs).

### 5.5 Exact spread (`money.spread`)
```python
def spread(total: int, weights: list[int]) -> list[int]:
    W = sum(weights)
    if total == 0 or W == 0: return [0]*len(weights)
    base = [total*w//W for w in weights]
    rem  = [total*w %  W for w in weights]
    r = total - sum(base)
    # give +1 to the r largest remainders; ties -> later index first
    order = sorted(range(len(weights)), key=lambda i: (rem[i], i), reverse=True)
    for i in order[:r]: base[i] += 1
    return base
```
Check: `spread(1000,[1000,1000,1000]) == [333,333,334]`. Order-level total discount `D` is spread over **line net amounts after item discounts** (weights = line net). Each line also gets its item-level discount (sum of `unit_savings` of its units). Invariants always true: `sum(line.item_discount + line.order_discount) == total_discount` and `gross − total_discount == total`.

### 5.6 Result shape
```json
{
 "total": 3400, "gross": 5000, "discount": 1600,
 "lines": [{"line_id":"l1","sku":"SHIRT","qty":2,"gross":4000,"item_discount":1600,"order_discount":0,"net":2400}, ...],
 "trace": {
   "version": 12,
   "applied": [{"rule":"Y","units":["SHIRT#1","SHIRT#2"],"saving":1600}],
   "rejected": [{"rule":"X","reason":"worse_total"}],
   "search": {"nodes": 14, "truncated": false, "components": 1}
 }
}
```
Rejected reason enum: `worse_total`, `exclusive_with:<ruleId>`, `condition_failed:<nth_visit|branch>`, `below_min_spend`, `no_match`, `once_per_30_days_claimed`. Logic after selection, for each *relevant* rule (those the index surfaced for this cart) not applied: conditions fail → condition_failed; once-per blocked → `once_per_30_days_claimed`; no candidates → `no_match`/`below_min_spend`; group already used by another rule → `exclusive_with:X`; otherwise `worse_total`. Sort applied by (rule id, first unit), rejected by (rule id). Canonical JSON for hashing: sorted keys, no whitespace. Store `sha256` of canonical result.

### 5.7 Compile & index (`compile.py`)
`CompiledRuleSet` is **immutable**: `version`, rules sorted by id, `by_sku: dict`, `by_category: dict`, `any_rules`, `order_rules`, `offer_ids`. `relevant_rules(cart)` = union of `by_sku[sku]`, `by_category[cat]`, `any_rules`, `order_rules`, filtered by cheap condition checks. With 500 rules and a 30-line cart this typically leaves tens of rules.

---

## 6. Data model (Postgres 16) — `app/store/db.py` runs this at startup under `pg_advisory_lock`

```sql
CREATE SEQUENCE IF NOT EXISTS rule_set_version_seq;
CREATE TABLE IF NOT EXISTS rule_sets(
  version      INT PRIMARY KEY,
  rules        JSONB NOT NULL,
  checksum     TEXT NOT NULL,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  published_at TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS ruleset_pointer(
  id INT PRIMARY KEY CHECK (id = 1),
  version INT NOT NULL REFERENCES rule_sets(version),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS quotes(
  id              UUID PRIMARY KEY,
  parent_quote_id UUID REFERENCES quotes(id),
  customer_id     TEXT NOT NULL,
  branch_id       TEXT NOT NULL,
  version         INT  NOT NULL REFERENCES rule_sets(version),
  cart            JSONB NOT NULL,
  facts           JSONB NOT NULL,   -- visit_number, month, blocked_offers  (replay uses these)
  result          JSONB NOT NULL,
  result_hash     TEXT NOT NULL,
  total           BIGINT NOT NULL,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS quotes_customer_idx ON quotes(customer_id, created_at);
CREATE TABLE IF NOT EXISTS customer_visits(
  customer_id TEXT NOT NULL, month TEXT NOT NULL, visits INT NOT NULL DEFAULT 0,
  PRIMARY KEY (customer_id, month)
);
CREATE TABLE IF NOT EXISTS redemptions(
  id             UUID PRIMARY KEY,
  quote_id       UUID NOT NULL UNIQUE REFERENCES quotes(id),
  final_quote_id UUID NOT NULL REFERENCES quotes(id),
  customer_id    TEXT NOT NULL,
  status         TEXT NOT NULL CHECK (status IN ('RESERVED','CONFIRMED','RELEASED','EXPIRED')),
  expires_at     TIMESTAMPTZ NOT NULL,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  confirmed_at   TIMESTAMPTZ, released_at TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS claims(
  customer_id   TEXT NOT NULL,
  offer_id      TEXT NOT NULL,
  status        TEXT NOT NULL CHECK (status IN ('RESERVED','CONFIRMED','RELEASED')),
  redemption_id UUID NOT NULL REFERENCES redemptions(id) DEFERRABLE INITIALLY DEFERRED,
  reserved_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at    TIMESTAMPTZ NOT NULL,
  confirmed_at  TIMESTAMPTZ,
  PRIMARY KEY (customer_id, offer_id)
);
```
(Make the `claims.redemption_id` FK deferrable because the redemption row and claims are inserted in the same transaction.)

---

## 7. API (all JSON; money ints)

| Method & path | Purpose |
|---|---|
| `POST /rulesets` | Body `{"rules":[...]}`. Validate + compile. Insert immutable row with `nextval` version. Returns `{version}` (unpublished). 422 lists all validation errors. |
| `POST /rulesets/{v}/publish` | One transaction: `UPDATE ruleset_pointer SET version=v` (upsert id=1), set `published_at`, `NOTIFY ruleset_published, 'v'`. Atomic across replicas. |
| `GET /rulesets/current`, `GET /rulesets/{v}` | Metadata (+ rules). |
| `POST /quotes` | Body `{customer_id, branch_id, lines:[{line_id, sku, category, unit_price, qty}]}`. Returns quote + result + header `X-Pricing-Ms`. |
| `GET /quotes/{id}` | Stored quote. |
| `GET /quotes/{id}/replay` | Reprice with stored cart + version + facts. Returns `{match, stored_hash, replay_hash, replay}`; must always `match: true`. |
| `POST /quotes/{id}/redeem` | Reserve once-per-N claims. See Section 9. Idempotent per quote id. |
| `POST /redemptions/{id}/confirm` | RESERVED→CONFIRMED, claims→CONFIRMED, visit counter +1. 409 `CLAIM_LOST` if a claim expired and was taken. Idempotent. |
| `POST /redemptions/{id}/release` | Abandon: RELEASED, claims→RELEASED. Idempotent. |
| `GET /quotes/{id}/lines/{line_id}/refund?qty=` | Refund = line net (whole line) — see 7.1. |
| `POST /simulate` **[L3]** | `{rules:[...] | version, quote_ids | last_n}` → reprice stored carts (with stored facts) under the draft; return per-quote delta and aggregate. Pricing is pure so this is cheap. |
| `GET /healthz`, `GET /readyz` | readiness = snapshot loaded + DB reachable. |

Errors: `{"error":{"code":"VALIDATION|NOT_FOUND|CLAIM_LOST|DB_UNAVAILABLE","message":...}}`. DB down → 503 for quote/redeem; the last snapshot stays loaded in memory.

### 7.1 Partial return
Whole line: `refund = line.net` (= gross − item_discount − order_discount). Example from the spec: line with order allocation 334 → refund = 1000 − 334 = 666 for a 1000 line. For `qty` k < line qty **[optional]**: spread the line's item and order discounts equally across its units using `spread()` (ties to last) and refund the last k units' net.

---

## 8. Versioning and replicas

`RuleSetCache` per replica:
- `current: CompiledRuleSet` replaced by **a single reference assignment** (atomic in CPython). Each request does `snap = cache.current` once and uses only `snap`.
- Refresher thread: `LISTEN ruleset_published` plus a poll of `ruleset_pointer` every 250 ms; if the version changed, load and compile it **first**, then swap the reference.
- `get(version)` for replay: LRU dict of compiled sets (size 16), loading from `rule_sets` on a miss.
- Startup: seed `seed/ruleset_v1.json` as version 1 if `rule_sets` is empty (guarded by advisory lock), publish it, load before `/readyz` returns 200.
- Documented bound: after publish returns, a quote on another replica might use the previous version for ≤ ~250 ms. Each quote is internally consistent and records its version.

**Facts** (only fetched if a relevant rule has `nth_visit` or `limits`): one query returns `visit_number` (= visits this month + 1, month key `YYYY-MM` from server time), and the **blocked offers**: claims for the relevant offer ids where `(status='CONFIRMED' AND confirmed_at > now() − N days)` or `(status='RESERVED' AND expires_at > now())`. Facts are saved in the quote so replay is exact. Pricing itself receives facts as plain data, so the engine stays pure.

---

## 9. Redemption and claims (the once-per-30-days hard core)

**Why at redeem:** quoting is read-only and many quotes may be abandoned; reserving at quote time would lock offers for carts that never convert. A claim is a **short-lived reservation (default `CLAIM_TTL_SECONDS=900`)** that becomes permanent only on confirm.

Atomic claim (per offer, `days` = rule's `once_per_customer_days`):
```sql
INSERT INTO claims(customer_id, offer_id, status, redemption_id, reserved_at, expires_at)
VALUES (%(c)s, %(o)s, 'RESERVED', %(r)s, now(), now() + make_interval(secs => %(ttl)s))
ON CONFLICT (customer_id, offer_id) DO UPDATE
   SET status='RESERVED', redemption_id=EXCLUDED.redemption_id,
       reserved_at=now(), expires_at=EXCLUDED.expires_at, confirmed_at=NULL
 WHERE claims.status='RELEASED'
    OR (claims.status='RESERVED'  AND claims.expires_at < now())
    OR (claims.status='CONFIRMED' AND claims.confirmed_at < now() - make_interval(days => %(days)s))
RETURNING redemption_id;
```
No row returned = lost the race. Under concurrency the second writer blocks on the row lock, re-checks the WHERE against the winner's committed row, and gets nothing. **Exactly one of 200 racers wins.**

`POST /quotes/{id}/redeem` algorithm:
```
load quote Q (404 if none)
excluded = []
loop (at most len(offers)+1 times):
    BEGIN
      INSERT INTO redemptions(id, quote_id=Q.original_id, final_quote_id=cur_quote.id, ...)
        ON CONFLICT (quote_id) DO NOTHING RETURNING id
      if no row: ROLLBACK; return existing redemption (idempotent replay)
      for offer in sorted(offers_applied_in(cur_quote)):      # sorted order avoids deadlocks
          if not claim(offer): lost.append(offer)
      if lost: ROLLBACK       # releases anything we won in this attempt
      else:    COMMIT; return redemption + cur_quote
    excluded += lost
    cur_quote = reprice(cart, snapshot of Q.version, facts + blocked_offers=excluded,
                        trace marks them once_per_30_days_claimed); persist as new quote with parent_quote_id=Q.id
```
Result returns `{redemption_id, status:"RESERVED", expires_at, quote: final_quote, lost_offers:[...]}`. The repriced quote is **priced under the same version** as the original (use `Q.version`), so version consistency holds.

Confirm (single transaction): `UPDATE claims SET status='CONFIRMED', confirmed_at=now() WHERE redemption_id=%s AND status='RESERVED' RETURNING 1`; the count must equal the number of offers in the final quote, else rollback and 409 `CLAIM_LOST`. Then redemption→CONFIRMED and `INSERT … ON CONFLICT (customer_id, month) DO UPDATE SET visits = customer_visits.visits + 1`. Release: redemption→RELEASED; `UPDATE claims SET status='RELEASED' WHERE redemption_id=%s AND status='RESERVED'`. Optional reaper (every 30 s) marks expired RESERVED redemptions EXPIRED and claims RELEASED — correctness does **not** depend on it because the claim WHERE clause already treats expired reservations as free.

---

## 10. Tests (pytest + hypothesis). Aimed at risk, not boilerplate.

**Unit**
- `spread`: `(1000,[1000]*3)→[333,333,334]`; zero total; zero weights; single line; weights with zeros; large values.
- percent half-up rounding; fixed capped at price; bps conversion rejects >2 decimals/floats.
- candidates: bogo same/different target chunking; bundle slice assignment; savings sum to `unit_savings`.
- compile validation: duplicate ids, group spanning layers, bad percent.
- order layer: threshold boundary (`net == min_spend` passes), group best-of, cap at net.

**Property (hypothesis)**
- `spread`: sum is always exact; each share ≥ 0; each share ≤ ceil(total·w/W); deterministic.
- **Search vs oracle:** random small carts (≤ 8 units) and ≤ 6 rules, compare B&B total against `harness/oracle.py` (exhaustive over the same candidate set with the same constraints). Must always be equal when not truncated.
- **Determinism:** same cart priced 50× in one process → identical canonical JSON; shuffling the rule list order or the order rules appear in JSON → identical result.
- Line-sum invariant: `sum(line discounts) == discount` and `gross − discount == total` for every random result.

**Golden:** `tests/golden/carts.json` (40 carts, Section 13) run through the pure engine.

**Integration (real Postgres via docker compose or testcontainers)**
- Claims race: 200 threads call `claim()` for one (customer, offer) → exactly 1 winner. Then release → exactly one of the next racers wins. TTL expiry (set TTL=1 s) → another redemption can take it. Confirmed claim blocks for N days, then frees (simulate by updating `confirmed_at`).
- Redeem idempotency: same quote redeemed 20× concurrently → one redemption row.
- Publish atomic: publishing while reads occur never exposes a half-state; pointer always references an existing row.
- Replay matches for quotes under old versions after a newer publish.

---

## 11. Harness (`harness/`, runs against the live compose stack; each script exits non-zero on violation)

- `gen_ruleset.py` — seeded generator: **500 rules** over 60 SKUs / 8 categories, mixed types, some groups, some stateful. Plus a `--version-tag a|b` mode where every rule id is prefixed `a-`/`b-` (used to detect version mixing).
- `gen_carts.py` — seeded 30-line carts (a normal one, and an "adversarial dense" one hitting ~100 candidate apps).
- `oracle.py` — exhaustive solver over the same candidate set (used by property tests and golden cross-check).
- `golden_run.py` — POST each golden cart, assert `total`; for the 8 greedy-wrong carts also assert `total < greedy_total` printed in the report.
- `determinism.py` — one cart ×1000 across both replicas; assert identical canonical `result_hash`.
- `publish_mid_load.py` — 8 threads quote continuously against both replicas; midway publish version B (`b-` ids) over A (`a-` ids). For every quote assert all applied/rejected rule ids share the prefix matching `quote.version`; afterwards replay **200** random earlier quotes and assert `match: true` and equal totals.
- `redeem_race.py` — one customer, a once-per-30 offer; create 200 quotes, then fire 200 concurrent redeems split across `:8081` and `:8082`. Assert: exactly 1 final quote contains the offer; the other 199 final quotes don't and their trace has `once_per_30_days_claimed`; the DB has exactly one RESERVED claim. Then: confirm winner; release scenario (release → a new redeem wins); TTL scenario (start stack with `CLAIM_TTL_SECONDS=2`).
- `invariants.py` — scan all quotes in DB: line sums exact; `total = gross − discount`; every quote's version exists; no `result_hash` mismatch on replay sample.
- `load_p95.py` — asyncio + httpx at **200 rps for 30 s** through nginx, 30-line cart, 500-rule set. Report p50/p95/p99 end-to-end **and** pricing-only (`X-Pricing-Ms`), error count, search node stats. Exit non-zero if p95 ≥ 50 ms. If it fails, write a cProfile summary to the report and apply the fix list in 12.1.
- `run_all.sh` — runs everything, writes `harness/REPORT.md` (commit the passing report).

---

## 12. Deployment

`docker-compose.yml`: services `postgres` (postgres:16, healthcheck `pg_isready`), `app1` and `app2` (same image, env `REPLICA_ID`, `DATABASE_URL`, `CLAIM_TTL_SECONDS`, `SEARCH_MAX_NODES`, ports 8081/8082), `nginx` (port 8080, round robin to app1/app2, `depends_on` healthy apps). Dockerfile: `python:3.12-slim`, non-root user, `uvicorn app.main:app --host 0.0.0.0 --port 8000` (1 worker per replica; connection pool size ~10). `docker compose up --build` must work from a fresh unzip with no manual steps. `Makefile`: `up`, `down`, `test`, `harness`, `lint`.

### 12.1 If p95 > 50 ms (fix order)
1. Confirm candidate generation only touches rules from the index.
2. Component decomposition on (verify it is actually splitting).
3. Bitmask ops and precomputed `maxdens`, avoid per-node list building.
4. Lower `SEARCH_MAX_NODES`.
5. Cache `relevant_rules` per distinct sku set (key = frozenset of skus/categories) on the snapshot.
6. Insert the quote row after building the response with a single statement (already a single insert).

---

## 13. Golden carts (hand-verified, write the full 40 in `carts.json`)

Catalog: `SHIRT` (apparel, 2000), `JEANS` (apparel, 5000), `CAP` (accessories, 1000), `SOCKS` (accessories, 500).
Format: `{id, rules, facts, cart, expected_total, expected_applied_rules, greedy_total?}`.

**8 where greedy is wrong (must beat greedy):**

| # | Cart | Rules | Expected total | Greedy gets |
|---|---|---|---|---|
| A1 | 2×SHIRT, 1×CAP (5000 gross) | X: buy 2 SHIRT get 1 CAP free; Y: 40% off SHIRT | **3400** (Y×2 = 1600) | 4000 (X first) |
| A2 | 1×SHIRT, 1×CAP (3000) | Bundle SHIRT+CAP price 2000 (save 1000); V: 40% off SHIRT (800); W: fixed 300 off CAP | **1900** (V+W = 1100) | 2000 |
| A3 | 2×JEANS (10000) | I: 5% off JEANS (saves 250 each); T: order threshold min 10000, 10% off | **9000** (skip I; net stays 10000 so T gives 1000) | 9500 (I first kills T) |
| A4 | 2×SHIRT (4000) | P (priority 10, group g, 5% off SHIRT); Q (priority 1, group g, 25% off SHIRT) | **3000** (Q saves 1000) | 3800 (picking P by priority) |
| A5 | 2×SHIRT, 2×CAP (6000) | BIG: bundle 2 SHIRT + 2 CAP price 4000 (save 2000); S: 50% off SHIRT (1000 each); C: fixed 500 off CAP | **3000** (S+C = 3000) | 4000 |
| A6 | 1×JEANS, 2×SHIRT (9000) | B: buy 2 get 1 cheapest free on apparel (free SHIRT, saves 2000); S: 40% off SHIRT (800 each); J: 20% off JEANS (1000) | **6400** (S×2 + J = 2600) | 7000 |
| A7, A8 | write two more of the same shape: *one overlapping multi-unit rule with a big saving vs. several single-unit rules that sum to more* (vary types: bogo-different-target vs fixed_off; bundle vs percent). Work out the answer by hand and put the arithmetic in a comment. | | | |

**Other golden carts to write (32):**
- single percent (1×JEANS, 20% → 4000); fixed capped (3×SOCKS, fixed 300 off → 600 total after 900 saving); fixed larger than price (fixed 800 off SOCKS 500 → 0).
- bogo same-target: SHIRT, JEANS, SHIRT, "buy 2 get 1 cheapest free" on apparel → free one SHIRT → **7000**; bogo with 4, 5, 6 eligible units (multiple chunks / leftover units).
- bundle alone (1×SHIRT, 1×CAP price 2500 → **2500**); bundle ×2 with 2 of each; bundle not triggered (missing component); bundle price higher than sum (no saving).
- order threshold: exactly at threshold passes, 1 below fails; fixed amount threshold.
- **Spread:** 3 lines of 1000 each, order threshold min 3000 fixed 1000 off → total **2000**, per-line order discounts **[333, 333, 334]**; another with lines 100/200/700 and 1000 off (verify by hand with largest remainder).
- exclusivity: P 10% vs Q 15% same group, 2×SHIRT → **3400** (Q wins), P rejected `exclusive_with:Q`; two rules in different groups stack on different units.
- tie-break: A (priority 1) and B (priority 2) both save exactly 200 on one SHIRT → B applied; and same priority → lower id wins.
- nth visit: 10% off order on 3rd visit, facts visit_number=3 → 4500 on a 5000 cart; visit_number=2 → 5000 and trace `condition_failed:nth_visit`; `every` mode with n=2.
- once per 30 days: offer fixed 500 off order; facts blocked → full price and trace `once_per_30_days_claimed`; not blocked → discounted.
- `max_uses_per_order`: percent rule limited to 1 use.
- no matching rules; empty relevant set; qty 1 single line; two lines with the same sku (unit numbering across lines).
- node-budget truncation case (tiny `max_nodes`) is deterministic and still valid (not required to be optimal).

Every golden test also asserts the line-sum invariant and `trace.version`.

---

## 14. Milestones (commit message in backticks; run tests before each commit)

| M | Work | Accept when |
|---|---|---|
| **M0** (~45 min) [L1] | Repo, PLAN.md, empty `DESIGN.md` with section headings and the **hard core named**, compose skeleton with postgres + app, `/healthz`. `chore: scaffold, plan, design skeleton naming the hard core` | `docker compose up` shows healthy app |
| **M1** [L1] | `money.py` (bps, half-up, `spread`) + unit tests + hypothesis for spread. `feat: exact spread and money helpers` | spread properties pass |
| **M2** [L1] | `model.py`, `compile.py` (validation + index), rule JSON schema tests. `feat: rule compiler and index` | validation tests pass |
| **M3** [L1] | `candidates.py` + tests. `feat: candidate applications for all rule types` | candidate tests pass |
| **M4** [L1] | `search.py` (B&B, tie-break, budget, decomposition) + `order_layer.py` + `price.py` + `trace.py`. `feat: best-price search with deterministic tie-break` | A1 example gives 3400 |
| **M5** [L1] | `harness/oracle.py`, property test search-vs-oracle, determinism tests, all 40 golden carts. `test: golden pack and oracle cross-check` | 40/40 green, oracle test green |
| **M6** [L1] | DB schema, store modules, `POST /rulesets`, publish, `POST /quotes`, `GET /quotes/{id}`, snapshot cache + refresher. `feat: versioned rulesets, quotes API` | quote via API returns same result as engine |
| **M7** [L2] | Replay endpoint + stored facts; replay tests incl. after new publish. `feat: quote replay` | replay `match:true` |
| **M8** [L2] | Facts fetch, claims, redeem/confirm/release, reprice-on-loss. `feat: once-per-30-days claims` | integration race test: 1 of 200 |
| **M9** [L1/L2] | Two replicas + nginx in compose; harness scripts `golden_run`, `determinism`, `publish_mid_load`, `redeem_race`, `invariants`. `feat: two replicas and harness` | all pass on live stack |
| **M10** [L2] | `gen_ruleset.py`, `load_p95.py`, profile and fix until p95 < 50 ms; write numbers to `REPORT.md`. `perf: meet p95 budget` | report shows p95 < 50 ms or profile + fix |
| **M11** [L1] | README, final DESIGN.md (your words), refund endpoint. `docs: design, readme` | fresh-clone run works |
| **M12** [L3] | `/simulate`; property tests for spread already done. `feat: rule simulation` | optional |
| **Final** | Unzip to a clean folder, `docker compose up --build`, `make test`, `make harness`. Zip as `YourFullName_P3.zip` (include `.git` or export commit log to `COMMITS.txt`), email. | all green |

---

## 15. DESIGN.md outline (1–2 pages; **write in your own words**)

1. **Assumptions** (money in minor units; one currency; units interchangeable per sku; thresholds measured after item discounts; groups don't span layers; server time for months).
2. **The hard core** (name it first): set packing, no-DB pricing, claim reservation, exact spread.
3. **Component diagram** (redraw Section 3 to match what you built).
4. **Data model** (table list with one line per table, note immutability of `rule_sets`, pointer row, claims PK as the serialization point).
5. **Consistency model**: immutable snapshots + atomic pointer; bounded staleness ~250 ms; quotes self-consistent; claims strongly consistent; replay uses stored facts.
6. **Search design**: candidate generation, B&B bound proof sketch, tie-break, node budget, decomposition, why not greedy, why not full DP.
7. **Failure modes and handling:**
   - Replica dies mid-publish → single transaction, nothing half-applied.
   - Replica dies after claim, before confirm → TTL frees the claim; reaper optional.
   - DB down → 503 for quote/redeem; replicas keep serving snapshot for replay cache hits only.
   - Duplicate redeem requests → unique `redemptions.quote_id`.
   - Two branches same second → PK + conditional upsert.
   - Search budget exceeded → deterministic best-so-far, flagged in trace.
   - Stale replica after publish → bounded, version recorded.
   - Client abandons order → explicit release or TTL.
8. **Left out on purpose + remaining risk:** time-window promotions, stackable item-level rules, exhaustive class-level candidate enumeration (search optimal only over generated candidates), multi-currency, auth, tax, partial-return by qty beyond equal spread, cache of facts, distributed rate limiting; risk of each in one line.

---

## 16. README outline

1. What it is (3 lines). 2. Run: `docker compose up --build`, URLs (8080 nginx, 8081/8082 replicas). 3. Example `curl` for publish, quote, redeem, confirm, replay. 4. `make test`, `make harness`, how to read `harness/REPORT.md`. 5. Env vars. 6. **Known limits** (copy from design "left out"). 7. **Next week:** exhaustive class-level enumeration, stackable item rules, time windows, facts cache, Prometheus metrics, simulation UI, load-shedding.

---

## 17. Interview prep (be ready to answer, with the file/function)

- *Why B&B and not DP?* Overlap structure across arbitrary rule types is a set-packing problem; DP over units is exponential; B&B with a valid density bound plus decomposition is fast on real carts and anytime via the node budget.
- *Why is your bound valid?* Split each app's saving equally over its units; any selection's saving ≤ sum of per-unit best density over used units ≤ over unused units. Order discount is monotone in net, and net only falls.
- *Why strict `<` pruning?* To explore equal-total alternatives so the deterministic tie-break is correct.
- *What happens at the node budget?* Deterministic best-so-far, flagged in the trace.
- *Why reserve at redeem?* Quotes are read-only and mostly abandoned; reserving there would lock offers; at redeem the claim is short-lived and confirmed later.
- *Why does the SQL give exactly one winner?* PK conflict makes the 2nd writer wait on the row lock; after the first commits its WHERE is false so it returns no row.
- *What if the order is abandoned / replica dies?* Release endpoint or TTL; expired reservations are claimable by the WHERE clause.
- *How is publish atomic?* Immutable rows + one-row pointer updated in one transaction; each request uses one snapshot reference.
- *Can a replica serve an old version after publish?* Yes ≤ ~250 ms; documented, and the quote records its version.
- *How does replay stay exact?* Stored cart + version + facts, pure engine, canonical JSON hash.
- *Where does the 1000-split-over-3 rule live and why ties-to-last?* `money.spread`; the spec's expected result is 333/333/334.
- *What did you cut and what is the risk?* Section 15 item 8.

---

## 18. Pre-submission checklist

- [ ] Commits at least every 2 hours (check `git log --date=iso`)
- [ ] `docker compose up --build` from a **fresh unzip** works
- [ ] `make test` green; `make harness` green; `harness/REPORT.md` committed with p95 numbers
- [ ] 40 golden carts incl. 8 greedy-wrong, all pass
- [ ] DESIGN.md (1–2 pages) in your own words, diagram matches the code
- [ ] README with run steps, known limits, next-week list
- [ ] No floats for money anywhere (`grep -rn "float" app/`)
- [ ] Zip named `YourFullName_P3.zip`, email sent to hr.india@aptos.com **before 11:00 PM IST**; send early
