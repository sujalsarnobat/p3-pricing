# Live harness report

2026-11-28T13:54:24.995847+00:00

## golden_run: PASS

```text

A1_bogo_vs_percent 3400 vs greedy 4000
A2_bundle_vs_singles 1900 vs greedy 2000
A3_item_kills_threshold 9000 vs greedy 9500
A4_priority_trap 3000 vs greedy 3800
A5_bundle_vs_two_singles 3000 vs greedy 4000
A6_bogo_vs_singles 6400 vs greedy 7000
A7_bogo_diff_vs_fixed 9800 vs greedy 10000
A8_bundle_vs_percent 4900 vs greedy 5000
c01_percent_single 4000 
c02_fixed_per_unit 600 
c03_fixed_larger_than_price 0 
c04_bogo_3_units 7000 
c05_bogo_4_units 9000 
c06_bogo_5_units 14000 
c07_bogo_6_units 14000 
c08_bundle_alone 2500 
c09_bundle_twice 5000 
c10_bundle_not_triggered 2000 
c11_bundle_price_higher 3000 
c12_threshold_exact 4500 
c13_threshold_one_below 5000 
c14_threshold_fixed_amount 5300 
c15_spread_333_333_334 2000 
c16_spread_100_200_700 0 
c17_spread_remainder 5900 
c18_exclusive_group 3400 
c19_different_groups_stack 6300 
c20_tiebreak_priority 1800 
c21_tiebreak_lower_id 1800 
c22_nth_visit_hit 4500 
c23_nth_visit_miss 5000 
c24_nth_visit_every 4500 
c25_once_blocked 5000 
c26_once_available 4500 
c27_max_uses_per_order 3200 
c28_no_matching_rules 2000 
c29_empty_rule_set 5000 
c30_single_unit_any 900 
c31_same_sku_two_lines 3000 
c32_node_budget_truncated 4000 
40 golden cases verified (39 live expected totals; tiny-budget case checked locally and API at configured budget)


```

## determinism: PASS

```text

1000 quotes across two replicas: identical hashes


```

## publish_mid_load: PASS

```text

488 quotes: no mixed versions; 200 historical replays match


```

## redeem_race: PASS

```text

200 concurrent redeems: 1 winner, 199 repriced; release, simulated expiry, confirm and idempotency pass


```

## load_p95: FAIL

```text

# Load benchmark
500 rules; 30 lines; 200 requests/s for 30 s; dense=False; target p95 < 50 ms.
Ruleset version: 48; observed search budgets: [500]
Scheduled: 6000; successful: 3693; errors: 2307; elapsed: 45.004 s; achieved throughput: 82.06 successful requests/s
End-to-end: p50=5225.170 ms, p95=13979.566 ms, p99=14828.407 ms
Pricing-only: p50=10.474 ms, p95=30.019 ms, p99=52.637 ms
Search nodes: min=501, mean=501.0, max=501
Truncated: 3693/3693 successful quotes
Errors: {'TimeoutError: ': 2307}
Latency target: FAIL
## Local pure-engine profile (not server wall-clock timing)
```text
         381224 function calls (375964 primitive calls) in 0.353 seconds

   Ordered by: cumulative time
   List reduced from 101 to 20 due to restriction <20>

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
       10    0.004    0.000    0.359    0.036 C:\Users\SUJAL SARNOBAT\P3\app\engine\price.py:18(price)
       10    0.000    0.000    0.191    0.019 C:\Users\SUJAL SARNOBAT\P3\app\engine\search.py:165(search)
       10    0.006    0.001    0.190    0.019 C:\Users\SUJAL SARNOBAT\P3\app\engine\search.py:56(_solve)
  5270/10    0.081    0.000    0.177    0.018 C:\Users\SUJAL SARNOBAT\P3\app\engine\search.py:121(dfs)
       10    0.003    0.000    0.149    0.015 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:103(all_candidates)
     2700    0.004    0.000    0.141    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:97(candidates_for_rule)
     1510    0.003    0.000    0.077    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:35(_percent_off)
     3210    0.003    0.000    0.070    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:23(_matching)
     5040    0.041    0.000    0.068    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\order_layer.py:19(evaluate)
     3210    0.037    0.000    0.067    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:24(<listcomp>)
     3460    0.030    0.000    0.041    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:10(_make_app)
     1510    0.002    0.000    0.041    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:37(<listcomp>)
     3880    0.004    0.000    0.039    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:36(<genexpr>)
    96300    0.030    0.000    0.030    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\model.py:27(matches)
      680    0.001    0.000    0.027    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:40(_fixed_off)
    60940    0.021    0.000    0.021    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\search.py:81(feasible)
      260    0.003    0.000    0.019    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:70(_bundle)
      250    0.002    0.000    0.014    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:45(_bogo)
     6680    0.007    0.000    0.011    0.000 {built-in method builtins.sorted}
      680    0.001    0.000    0.011    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:42(<listcomp>)



```
Next steps: inspect queueing, DB latency, CPU contention and truncation; tune budget only if golden and oracle checks remain green.


```

## invariants: PASS

```text

8339 persisted quotes: allocation, version and hash invariants pass


```