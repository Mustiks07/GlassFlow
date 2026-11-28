# Frozen FINAL-H01–H04 protocol

29 November 2026, before running new research arms. Runtime correctness repairs are distinct from experimental search promotion.

## Inputs and comparison

Five families, in order: dense rotation-sensitive packing, large targets displacing blockers, material/premium/defect eligibility, whole tempered stock with locks/occupancy, global free-original scarcity. Geometry seeds 1709, 1987, 2683 and 3121 change dimensions and compatibility. Solver seeds 17 and 53. Permutation seed 8811 independently renames and reorders rows. A content hash ignores labels and order, retaining dimensions, material type, defects, original status, required relationships and order membership. Duplicate geometries cannot count as repeats. Freeze separate holdout geometries before evaluation; the sealed assistant exam is unrelated.

Pilot uses the first geometry per family with seed 17 (mechanism and timing only). Worker count one, native BLAS/HiGHS thread caps one, serial execution and alternating arm order. A bounded development run of 1 second per arm precedes 20-second short and 600-second long experiments; the latter require shared-machine scheduling. A new Python process includes startup in every end-to-end equal-budget comparison. Record both wall time and CPU, peak process memory, time to first valid and improvement trajectory, stop status, valid coverage, free originals, orders, material value and input/version. Keep missed-budget and unsuccessful outcomes. Ablate H01, H02 blocker hops, H02 hints, H03 exchange and pattern deletion against existing search and best-of-K. No hidden data or third-party solution rows.

## Gates

Average the two solver seeds within each geometry, compute paired improvements in coverage percentage points, then the median across distinct geometries. Report a reproducible percentile bootstrap 95% interval over paired geometries (10,000 resamples, seed 4081, stratified by family). Promotion requires median gain at least 0.10 pp, positive median in at least three families, no individual geometry losing more than 0.10 pp, no invalid/partial output, no missed original quota, locks or ownership, no short-budget SLA regression and matching independent held-out evidence. Five-instance mechanism pilots cannot authorize production promotion. All arms retain a valid baseline incumbent. Compare bounds separately at fixed background time; accept only the tighter independently verified bound for exactly the same snapshot and rules.

## Interpretation

H01 may cut off assignments only after a full, exact single-piece infeasibility proof. UNKNOWN stops or defers the subproblem. H02 expands to alternate homes of blockers and tests target-only/hint-free controls. H03 is evaluated globally after merging geometry patterns, including fixed assignments and quotas. H04 verifies every strip coefficient from all feasible orientations. A certified bound covers only the primary area objective. Genuine geometry changes, repeats on differently named rows, local optimality, proof and measured physical execution each have different meanings.

CP-SAT statuses and interval semantics follow the [official solver guide](https://developers.google.com/optimization/cp/cp_solver) and [OR-Tools model specification](https://github.com/google/or-tools/blob/stable/ortools/sat/cp_model.proto).

## Executable arm definitions, frozen before pilot output

The original portfolio uses its entire end-to-end allowance. Best-of-K spends 45% on the declared seed and remaining time on seed+1. Exchange-only spends 45% on each seed and 10% on the pattern master. Single H01, H02, no-hops and no-hints arms spend 40% on existing search and 60% on the respective operator. Combined/no-deletion spend 40% on original search, 23% on H01, 23% on H02 and 14% on the global pattern master. No-exchange spends its final 37% on H02. Every arm competes with its validated incumbent and checks new best coordinates with the unmodified official validator. Strict trials use one pinned core, a fresh process, an end-to-end watchdog and checkpoint retention. Functional trials share warmed dependencies and have no generalization or SLA interpretation. Actual time used can be less than the assigned cap when a bounded mechanism finishes.

The 5-family development panel uses the geometry seeds above. The same-family source generator and permuted repeats are not an independent holdout. A broader promotion decision requires a separate evaluator and a different held-out geometry source.

Before the first strict run, the supervisor was instrumented to sample native process CPU and peak working set through the Windows process handle, including deadline terminations. Baseline and plain best-of-K skip candidate-specific Python model imports and pattern bookkeeping. The common independent checks, checkpoint persistence and deadline remain identical. These instrumentation changes follow the functional run; its archived timings remain descriptive only.

A pre-strict H02 mechanism check uses five target-compatible occupied sheets and a sixth blocker-only sheet. It exposed a truncated frontier: filling every window slot from the target prevented the required hop. The revised operator batches the target-compatible roots and reserves slots across blocker depths. The target-only ablation uses the same root batches. The original 50 functional rows remain archived under their original SHA; strict results must identify the later mechanism SHA.

Before strict runs, the research exchange now rejects donors from a different captured input, active reservation digest or minimum-free policy even if their geometry happens to fit. An explicit stale and altered-quota control exercises the provenance check. Search resource settings and random seeds can vary within the same captured physical problem.
