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
