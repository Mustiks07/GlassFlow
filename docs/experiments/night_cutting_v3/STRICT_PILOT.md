# Strict 20-second cutting pilot

**NO_PROMOTION.** All ten paired comparisons tied on covered area, complete orders, free original remnants and replacement value. The combined research portfolio produced its first validated plan later than the baseline in every pair. The production baseline remains the selected search configuration.

The integration owner reserved a quiet window. Exactly twenty processes ran serially at commit `81c335a93b88a6e2fb92070e995aa8db188ea5c5`, with the same cutting module tree as the integrated build (`2b485b36fe61cf50a18998fc4549d13665b57573`). The launcher and its descendants inherited the affinity mask for logical CPU 0. Each search worker independently pinned and recorded that core. The 20-second ceiling included process startup, imports, search and checkpoint validation. Every worker finished before its deadline, with zero forced stops and zero missing results. The maximum observed end-to-end duration was 19.453 seconds.

The five geometry hashes come from the committed geometry manifest, SHA-256 `9072f527c4b83ae41d8a5f39c1f030fa54ac471884764502cdd00c64f01bb2f6`. Geometry seed 1709, solver seeds 17 and 53 and permutation seed 8811 were recorded before the first result. Each seed pair used the same generated input and alternating arm order. The gates were recorded in the [frozen protocol](PROTOCOL.md), SHA-256 `f040c6c064be949e25c8060a5b58cb13f0e063f6931f4d582469f2b8abc0402a`.

| Family | Area in all four runs (mm²) | Complete orders | Free originals | Replacement value (₸) |
| --- | ---: | ---: | ---: | ---: |
| Dense | 13,581 | 6 | 0 | 81.49 |
| Blockers | 10,950 | 8 | 0 | 65.70 |
| Premium | 7,154 | 0 | 1 | 50.33 |
| Tempered | 18,195 | 5 | 1 | 207.85 |
| Quota | 8,855 | 0 | 4 | 79.70 |

The median and worst paired gains were 0.000 percentage points. Zero families had a positive median. The frozen family-stratified bootstrap produced [0, 0] on these five developer geometries. With one geometry per stratum this interval is degenerate and gives no evidence about generalization. The targets of 0.10 percentage points median gain and three improving families were both missed. No independent holdout was evaluated here.

All 20 persisted plans were reconstructed after the timed run and passed both the original geometry validator and the constrained snapshot check, including coverage completeness, locks, occupied/unavailable stock and the free-original quota. Recomputed areas, orders, replacement value and free originals matched the recorded values. Every improving checkpoint within each combined arm originated in its original-search phase. The H01 subproblems and H02 windows explored candidates. The H03 pattern master reached its pool optimum in every combined run. Those operations did not improve the incumbent on this panel.

| Resource (median across ten runs) | Baseline | Combined |
| --- | ---: | ---: |
| End-to-end wall time (s) | 8.727 | 4.586 |
| Time to first validated plan (s) | 1.906 | 2.446 |
| Worker process CPU (s) | 8.227 | 4.078 |
| Worker peak working set (MiB) | 177.828 | 178.202 |

The worker measured its own process CPU time and queried its peak working set via Win32. The supervisor's extra `observed_process_cpu_s` and `observed_peak_mib` fields measured the Windows virtual-environment redirector (`Python Launcher`); the archive preserves these raw fields, and the table uses the actual worker counters. The redirector caveat also limits claims about forced process-tree termination. All twenty workers exited naturally. A future experiment with forced timeouts should supervise the actual worker process tree directly.

The [compressed evidence](strict-pilot-20s.json.gz) includes all coordinates, ordered trajectories, per-arm stop reasons and timing, resource counters, validator digest, frozen run configuration, logs, post-run checks, and per-file hashes. The evidence SHA-256 is `b0586c3ccd2884d358f7037022f411b4bb6f1924ee0b11a3bb46e8ac8c78ac08`. No 600-second experiments or additional search arms ran in this window.

