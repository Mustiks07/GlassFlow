# Night cutting v3

Base 7157484a451ba6c09aad8025ce257426d3186534, branch `codex/night-cutting-v3`. Model assigned: GPT-6.2 Astra. Independent gold was sealed before this work and was not consulted.

## Correctness checkpoint

* Locked `uv sync --locked --all-groups` (exit 0), isolated worktree venv.
* Four fresh regression probes on base: six failed assertions, two negative controls passed (exit 1). HTTP D1 returned 0 vs 400 mm², PATCH after first cut returned 200, two constraints falsely certified 100 mm² (free-original quota and occupied piece), both eligible tempered lock kinds lost to a larger competitor.
* BUG-03: the running production reservation freezes parent metadata before any version bump. Valid operator progress, persisted restart, single U06, inventory balance and two generations tested. `uv run pytest -q tests/cutting/test_execution_production.py` (2 passed, exit 0). Backup/restore validation belongs to the integrated candidate.
* Remaining at this checkpoint: D1 search, hard-snapshot proof checks, tempered mandatory matching, FINAL H01–H04.
