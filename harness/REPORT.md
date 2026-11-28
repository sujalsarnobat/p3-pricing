# Live harness report

2026-11-28T14:25:46.632074+00:00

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
Ruleset version: 92; observed search budgets: [500]
Scheduled: 6000; successful: 5236; errors: 764; elapsed: 44.870 s; achieved throughput: 116.69 successful requests/s
End-to-end: p50=5712.986 ms, p95=14757.337 ms, p99=14989.370 ms
Pricing-only: p50=0.188 ms, p95=0.469 ms, p99=0.666 ms
Search nodes: min=501, mean=501.0, max=501
Truncated: 5236/5236 successful quotes
Pricing cache status: {'HIT': 5236}
Errors: {'TimeoutError: ': 764}
Latency target: FAIL
## Local pure-engine profile (not server wall-clock timing)
```text
         381228 function calls (375968 primitive calls) in 0.165 seconds

   Ordered by: cumulative time
   List reduced from 99 to 20 due to restriction <20>

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
       10    0.002    0.000    0.169    0.017 C:\Users\SUJAL SARNOBAT\P3\app\engine\price.py:18(price)
       10    0.000    0.000    0.090    0.009 C:\Users\SUJAL SARNOBAT\P3\app\engine\search.py:165(search)
       10    0.003    0.000    0.089    0.009 C:\Users\SUJAL SARNOBAT\P3\app\engine\search.py:56(_solve)
  5270/10    0.040    0.000    0.083    0.008 C:\Users\SUJAL SARNOBAT\P3\app\engine\search.py:121(dfs)
       10    0.001    0.000    0.069    0.007 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:103(all_candidates)
     2700    0.002    0.000    0.065    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:97(candidates_for_rule)
     3210    0.001    0.000    0.036    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:23(_matching)
     3210    0.020    0.000    0.034    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:24(<listcomp>)
     5040    0.018    0.000    0.031    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\order_layer.py:19(evaluate)
     1510    0.001    0.000    0.031    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:35(_percent_off)
    96300    0.015    0.000    0.015    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\model.py:27(matches)
      680    0.001    0.000    0.014    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:40(_fixed_off)
     3460    0.009    0.000    0.014    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:10(_make_app)
     1510    0.001    0.000    0.014    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:37(<listcomp>)
     3880    0.002    0.000    0.012    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:36(<genexpr>)
      260    0.002    0.000    0.011    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:70(_bundle)
    60940    0.009    0.000    0.009    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\search.py:81(feasible)
      250    0.001    0.000    0.007    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:45(_bogo)
      680    0.000    0.000    0.005    0.000 C:\Users\SUJAL SARNOBAT\P3\app\engine\candidates.py:42(<listcomp>)
     6680    0.004    0.000    0.005    0.000 {built-in method builtins.sorted}



```
Next steps: inspect queueing, DB latency, CPU contention and truncation; tune budget only if golden and oracle checks remain green.


```

## invariants: PASS

```text

20650 persisted quotes: allocation, version and hash invariants pass


```