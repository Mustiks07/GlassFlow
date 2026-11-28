# H1-v1 measured result: NO_PROMOTION

Frozen source/protocol/inputs: `56ad6aa343dcaac743dbf0549393a1f201c63d36`. Run code checkpoint: `0a337a7ec1477de1a1e34e9c36da9746fa781126`. Start:28 November2026,18:14:30UTC. All18 fresh processes ran sequentially in the integrator-authorised quiet window; no candidate, threshold, input or resource-observer changes were made during trials. Production retains the existing CuttingSolver.

Nine paired cases produced **0 wins,7 ties,2 losses**, median covered-area delta0mm². The required positive median, four attributable wins and wins in two families all failed. Capacity seed53 also lost0.3074% of total demanded area, exceeding the frozen maximum regression0.1%. No speed, coverage or economic improvement is claimed.

| Input family | Seed | Baseline covered mm² | H1 covered mm² | H1−baseline mm² | H1 pricing exercised before selected result |
| --- | ---: | ---: | ---: | ---: | --- |
| Original open pack | 11 | 110697100 | 110697100 | 0 | No |
| Original open pack | 29 | 110651900 | 110651900 | 0 | No |
| Original open pack | 53 | 110653300 | 110653300 | 0 | No |
| Synthetic capacity | 11 | 7460400 | 7460400 | 0 | Yes |
| Synthetic capacity | 29 | 7458800 | 7453600 | −5200 | Yes |
| Synthetic capacity | 53 | 7480800 | 7437200 | −43600 | Yes |
| Synthetic conflicts | 11 | 5365800 | 5365800 | 0 | No |
| Synthetic conflicts | 29 | 5365800 | 5365800 | 0 | No |
| Synthetic conflicts | 53 | 5365800 | 5365800 | 0 | No |

The three capacity candidates reached the altered exact-pricing stage and generated columns, so their failure cannot be explained solely by an unexercised hypothesis. Open/conflicts ties provide no attribution to H1. Capacity seed29 also completed12 whole orders against baseline13; remaining pairs tied on whole orders. All selected plans retain at least five free original remnants.

The fixed allocation was20s solver wall budget, one worker, one native-process CPU affinity core11 and1GiB observed native-memory ceiling. Seven processes completed normally. Eleven were stopped at the common deadline; their valid in-budget incumbents remain the selected results. These are bounded retained-incumbent outcomes, not11 successful normal exits or proofs of optimality. Every selected event elapsed≤20s. No interrupted observations were discarded. The highest sampled peak was400105472bytes.

Memory evidence has a limitation: conflicts/29/H1 reports a peak of3584000bytes, implausibly low for the imported native solver. The post-run checker flags this. The observer returns0 when a Windows memory query fails and the parent retains its maximum successful sample; the run does not retain individual query failures, so this specific cause cannot be proven. The ceiling is observational, not an OS hard limit, and these data cannot establish complete memory enforcement. This weakens resource evidence and does not change the already negative promotion decision. The frozen observer was not repaired and rerun selectively.

Post-run verification loaded each immutable input DTO directly, independently of the trial generator/candidate, replayed all18 retained selected placement sets through the strict geometry validator without running a solver, recalculated covered area/complete orders/free originals, compared duplicate trial/report bodies, validated source/input/row hashes, budget/affinity values, pair deltas and promotion gates. Result: **0 verification errors**, with the memory warning above. `verification.json` preserves per-file and per-selected-plan SHA256 values. Source and inputs match the pre-trial frozen commit. This is verification by the C2 author using the production independent validator; an external blind review is a separate step. Earlier event logs omit placement rows, so only retained selected plans can be replayed after the run.

Reproduction of this verification, without a new benchmark:

```powershell
uv run python docs/experiments/next_cutting/verify_results.py docs/experiments/next_cutting/results/H1-v1-20261128T181430
```

Evidence: `comparison.json` contains all observations and the unchanged gate decision; the18 individual JSONs retain selected placements, event timing/counters, exit state, startup, memory observations and stderr; `verification.json` contains the separate replay. Synthetic cases are disclosed engineering tests. This20s series is not directly comparable with historical long-budget contest coverage, does not replace accepted CSVs and does not establish a closed-exam result, measured labour saving, profit or physical production fact.

Next research, if authorised, needs a new frozen protocol. Possible diagnostic directions are LP/pricing time allocation and native memory-observer reliability; neither is enabled in production or retrofitted to this negative trial.
