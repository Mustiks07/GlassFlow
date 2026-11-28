# Night cutting v3

Base 7157484a451ba6c09aad8025ce257426d3186534, branch `codex/night-cutting-v3`. Model assigned: GPT-6.2 Astra. Independent gold was sealed before this work and was not consulted.

## Correctness checkpoint

* Locked `uv sync --locked --all-groups` (exit 0), isolated worktree venv.
* Four fresh regression probes on base: six failed assertions, two negative controls passed (exit 1). HTTP D1 returned 0 vs 400 mm², PATCH after first cut returned 200, two constraints falsely certified 100 mm² (free-original quota and occupied piece), both eligible tempered lock kinds lost to a larger competitor.
* BUG-03: the running production reservation freezes parent metadata before any version bump. Valid operator progress, persisted restart, single U06, inventory balance and two generations tested. `uv run pytest -q tests/cutting/test_execution_production.py` (2 passed, exit 0). Backup/restore validation belongs to the integrated candidate.
* Remaining at this checkpoint: D1 search, hard-snapshot proof checks, tempered mandatory matching, FINAL H01–H04.

## D1, proof and tempered checkpoint

* D1 seeds its search from previous coordinates, retains a complete verified fallback and validates every returned candidate on the common actual constraints. The real durable HTTP job improves a stored all-NEW revision from 0 to 400 mm² without reserving either original. Cancellation retains a complete snapshot checkpoint.
* The rational upper and coordinate witness have separate checks. A full witness requires original quota, exact occupied placements, every requested lock and current availability. Certificate identity includes the original quota, remnant versions and the active reservation identity/version/owner digest for persisted stock. The HTTP methods recapture the selected revision and its declared locks/configuration/exclusions. Revision is an optional verification request field. A changed original invalidates the old certificate and removes the false optimum claim from the recomputed report.
* Tempered mandatory assignment and placement endpoints are reserved before free weighted matching. Explicit coordinates/rotation must satisfy the whole-piece rule. Older coordinate-free whole-piece locks retain their interpretation. An incompatible required edge and two mandatory parts for one piece are explicit conflicts. A heuristic search miss alone carries a separate issue.
* `uv run pytest -q tests/cutting/test_decision_scenarios.py tests/cutting/test_quality_certificates.py tests/cutting/test_review_fixes.py -k "max_area_job or certificate or constrained_exact or tempered"` passed (19 selected). Durable HTTP tempered worker and quota-loss/tamper HTTP checks also passed (2/2). Ruff passed on all owned modules and tests. Study decisions and quantitative gates are frozen in `docs/experiments/night_cutting_v3/PROTOCOL.md`. No search promotion.

## H04

Ordinary-stock projection inequalities rebuild each coefficient from all individually feasible rotations and use the official expanded gap geometry. Tempered stock is excluded. The exact rational verifier rejects altered direction, coefficients, missing eligible columns and wrong capacity. On a 21 × 14 original with three 3 × 3 parts, the full-grid oracle gives 18 mm²; the strip upper is tighter than the expanded-area bound. This is a bound-only gain. Durable proof job supports 1–60 seconds separately from layout search, keeps the smaller independently checked rational upper per captured snapshot/rules, and survives rerun through object storage. `POST /plans/{id}/quality-certificate/jobs` and `POST /cutting/scenarios/{id}/quality-certificate/jobs` accept dataset_id, optional revision, budget_seconds and idempotency key. GET plan evidence and scenario detail use stored results. Integration registration is `cutting.area-proof` → `proofs.solve_area_proof`, `validate_area_proof`, `store_area_proof`. Background job and synthetic exact/tamper tests are in the cutting suite.

## H01–H03 mechanisms and frozen comparison harness

Experimental solvers are isolated in `docs/experiments/night_cutting_v3`. H01 uses a component/window assignment master and obligatorily places every element of each proposed sheet in a separate exact geometry oracle. Only INFEASIBLE generates a subset cut. H02 extends from a blocked target to destinations of its resident parts, uses optional coordinate and presence hints, and retains frozen exterior geometry. H03 shares independently valid coordinate patterns across branches and allows deletion of unlocked elements under a single global original quota and order objective. Original geometry validation and the unmodified official validator guard benchmark checkpoints.

Positive synthetic controls: H01 requires one no-good, then achieves 576 mm²; a forced UNKNOWN preserves all-NEW and adds zero cuts. H02 target-only gives 1225 mm², transfer to a square sheet ineligible for the long target gives 2025 mm². The overlapping H03 patterns give 800 mm² without deletion and 1200 mm² with deletion. `uv run pytest -q tests/cutting/test_night_research.py`: three pass. Content fingerprints are invariant to ID/row-order/solver seed, and all 20 generated geometries are distinct. These are development examples. A held-out win and production search promotion remain unproven.

## Adversarial follow-up

Two additional red-to-green probes exposed tighter failure windows. After a different revision acquired the original, GET proof still called 100 mm² feasible for the unowned historical plan. It now rejects the foreign reservation while retaining proof for the exact owning revision. Forced interruption immediately before nested D1 search returned discarded a valid 400 mm² improvement and retained only 0. The search now publishes improved, fully validated, baseline-relative alternative bundles as soon as it discovers them and checks its allocated deadline. Verified bounds are stored per snapshot AND checker rules; corrupted stored bytes are rejected and replaced with a freshly checked bound. Backup/restore now forms part of the partial-cut acceptance: snapshot after one cut, finish on the live DB, request real restore, restart, see one actual cut, finish exactly once, verify children and immutable U06. Targeted pytest assertions and Ruff all passed.

Functional ablations used all 10 arms on 5 families (50 runs, 5 geometry hashes, 1 solver seed, one pinned CPU, budget up to 1 second per warm arm). 50 valid, zero missing. Combined area vs quick baseline: 13581/13581 dense, 10950/10950 blockers, 7154/6986 premium, 18195/18195 tempered, 5711/0 quota. Two wins in five families and median gain 0 pp, hence NO_PROMOTION. Warm, shared-machine timings and single-seed data carry no SLA or transfer claim. First diagnostic run stopped at native memory accounting (WinError 6); corrected 64-bit API declaration and reran all arms. Complete results and exact coordinates are in `docs/experiments/night_cutting_v3/functional-evidence.json.gz`. Reproduce with `uv run python docs/experiments/night_cutting_v3/pilot.py --mode functional --seconds 1 --output .qa/new-functional`. An independent H05 investigator received the quota regression and a falsifiable alternative.

The same two-owner HTTP probe uncovered a neighbouring confirmation defect: direct plan commit with the competing owner string returned 200 although the D1 confirmation path refused the transfer. The canonical commit now refuses the conflicting owner before mutating the previous revision. The current owner can still transfer the reservation; proof ownership follows the actual committed revision.

## Reproducible handoff

| SHA (cutting branch) | Scope |
|---|---|
| `cdbeeb6598490109ef313bb5e159d64b93c8cc71` | Parent metadata guard after physical work starts |
| `996c2dcb03ac8f0e90bf6ab16e4b52bd100b266e` | D1 actual search, complete witness checking, mandatory tempered endpoints |
| `394a727981a3d75ef8e8dba8f0dfc98e1f9a1729` | Strip bounds, durable background D5 endpoints |
| `e0df48b75f0cba4c5909ea99293fb5c3030baf68` | Real backup/restore continuation, D1 incumbent checkpoint, owned witness, tamper recovery |
| `59825c43059c46178330738f3c48310e7e6b5f73` | Canonical commit owner guard |
| `83ccb5d524860aa49f68b46672b2d367cee13b51` | Exhaustive 45-witness constrained oracle |
| `ac91516fb760b2dc8ff09f562dad422909255e2d`, `2c501bd`, `6532218c27625fa6af306d85569431b8de3286c0` | Frozen original research mechanisms, resource accounting, 50 complete functional outputs |
| `62be2ccfe6b6cb00a931b4f007cdcf3d1ea8d553`, `76b1f7c4ce2aefc23d60fda360cfec6e6f9b8997` | Strict single-core supervisor, H02 frontier correction on independently constructed six-piece positive control |

`functional-evidence.json.gz` file SHA-256 is `a4d93017bf065cce3aab6d55fc5993b7655715f1596974e4e4e52137c35e8a88`. After decompression it contains the input geometry fingerprints, unchanged official validator digest, full placements, free counts, orders, values, metrics and stop reasons for every arm.

To repeat the complete reduced correctness set use `uv run pytest -q tests/cutting/test_quality_certificates.py tests/cutting/test_decision_scenarios.py tests/cutting/test_execution_production.py tests/cutting/test_night_research.py`. Its individual subsets above were run and passed; no claim of a full-suite run here. The project-wide suite, emitted contracts, UI/executable acceptance and release hashes belong to the integrated candidate. No formal closed inputs, outputs or 600-second promotion evidence were obtained in this branch.

Additional D1 neighbors passed at the frozen runtime: `uv run pytest -q tests/cutting/test_decision_scenarios.py -k "repair_preserves or operator_interval or free_original or complete_alternatives"`, four pass, exit 0. The BUG-03 fix applies before attempted metadata writes. A database already containing a version bump made by an older build after physical cuts remains a manual reconciliation case; this change never rewrites completed production history. Preserve the database/backup, execution reference, physical parent and audit history for the operator. Physical verification and explicit reconciliation are required before any further stock release or use in that legacy case.

The post-integration T16 regression was reproduced and fixed in `e6ca46ec41a6ca38b4c1ee0b620ef91eef15832d`. The original placement assertion passed, and candidate timing now writes to the pytest temporary directory. The separate packaging investigation and executable smoke are recorded in [T59 native diagnostics](T59_NATIVE_DIAGNOSTICS_V3.md).

The scheduled [strict 20-second pilot](../experiments/night_cutting_v3/STRICT_PILOT.md) completed all 20 runs on the fixed 81c335a implementation. All ten pairs tied. The median coverage gain was 0 pp and no family improved. The post-run replay revalidated every coordinate witness against both validators. NO_PROMOTION.
