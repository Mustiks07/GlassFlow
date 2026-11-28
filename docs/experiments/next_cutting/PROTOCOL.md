# H1: reduced-cost capacity priority for exact pricing

28 November 2026. **Frozen before trials. No promotion or improvement is claimed.**

Problem: `CuttingSolver.price_cpsat` shuffles compatible ordinary remnants and spends the next six exact-pricing slots on that order. Some pieces cannot contain enough positive reduced-profit parts to beat their LP remnant/free-piece penalties. Random selection can waste scarce native-search time.

H1 replaces only that selection order with a fractional-knapsack upper potential: positive part reduced profits `area - part_dual`, expanded rectangle area `(L+3)*(W+3)` and trimmed expanded capacity `(sheet_L-7)*(sheet_W-7)`, minus remnant/free-piece dual penalties. Higher potential goes first. Scores are floating-point search heuristics, **not** rational proof certificates or globally complete pricing. Remaining solver, constraints, objectives and validators are unchanged.

This differs from N11 scarcity-directed LNS, N12 locations, and N14 component scheduling. Those negative results remain unchanged. Neither old experimental variants nor precomputed contest answers are imported by production.

## Paired inputs and resources

- Families: genuine original open pack; new `capacity` and `conflicts` synthetic generators documented in compare.py. Synthetic families are disclosed engineering tests, not a blind exam.
- Seeds:11,29,53. Same immutable input per paired baseline/H1 run; IDs differ from original inputs on synthetic families.
- Baseline: unchanged current CuttingSolver; candidate: research-only PriorityPricing subclass. Source and protocol SHA256 are recorded before the first trial.
- Standard profile,20 seconds solver wall budget,workers1,one OS CPU affinity,1GiB observed native memory limit,max_pool_patterns10000,minimum_free_remnants5.
- Fresh subprocess per observation; baseline/candidate order alternates by pair. Never run observations concurrently or alongside heavy tests/optimizers. Native startup before solver timing is recorded separately by the harness.
- Every published complete incumbent is independently validated; only events with elapsed≤20s count. Late returns cannot improve the selected result. Cancellation/deadline keeps the last accepted incumbent. Raw selected placement rows and their hashes are retained for a second check.
- Record all failures/timeouts/no-result cases; do not discard them. Preserve interrupted/pilot results separately. Report actual OS memory sampling and stop reason; do not claim a clean computer or human time measurements.

## Promotion rule

All nine paired cases must have independently valid complete results and respect requested free-piece/resource constraints. Candidate median covered-area delta must be positive, win at least four pairs across at least two families, and have no paired area loss greater than0.1% of that input's total demand. No invalid result, lost incumbent or material regression is acceptable. Report whole orders and actual exact-pricing calls/additions as secondary evidence. A candidate that never reaches exact pricing has no demonstrated H1 benefit.

If these thresholds fail, production retains baseline and the complete negative result. Any later hypothesis/threshold/input change requires a new versioned protocol, not reinterpretation of these observations. No65% coverage, closed score, profit, actual sales or first-place claim follows from this experiment.
