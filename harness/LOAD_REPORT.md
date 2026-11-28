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
