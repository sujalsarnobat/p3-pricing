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
