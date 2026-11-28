# Night product v3

Branch: codex/night-product-v3. Base: 7157484a451ba6c09aad8025ce257426d3186534.

## Reproduction and first fixes

Reproduced original `.qa/astra-night/product_http.py --workflow-only` against production composition (exit 0): changing independent R090 caused selected R006 warehouse check 409 ORDER_STALE; reminder list 409 QUOTE_SOURCE_CHANGED; UI reminder body without compatibility gave 422 while explicit compatibility succeeded. Local JSON remains ignored under .qa.

BUG09: commitments compare saved authoritative quote/customer/price/mapping/selected remnant fields, excluding only live alternative suggestions. New hashes use that projection; legacy saved facts are compared directly. Conflict responses retain advisory alternatives. Own reservation identity/version remains strict. Production test proves second manager reserves alternative, original manager warehouse-check → handover → single U06 using original reservation.

BUG10: only enumerated object-level source errors become durable per-reminder stale + specific code/reason. System failures propagate. Workflow projection follows same rule. Cancellation remains available. Production test proves list/card 200 after KB update, unaffected task confirm, repeat reads unchanged, stale cancellation.

Checks: `uv sync --locked --all-groups` exit 0. `uv run pytest tests/platform/test_night_order_reminders.py tests/platform/test_orders.py tests/crm/test_crm.py -q` 26 pass (initial rerun retained compatibility conflict alternatives). `uv run pytest tests/platform/test_night_order_reminders.py -q` exit 0, 2 pass, normal command without extra PYTHONPATH. Ruff targeted exit 0 after import fix.

Next: independent cutting improvement, accepted bytes archive, canonical quote/remnant selection in UI, subject-specific CRM, concrete cards, explicit unknown-service flow. Root owns exports/platform DTO and registration, regenerates schemas after integration. No external delivery or human first-use acceptance claimed.

## Independent improvement and pinned delivery

BUG11: a completed validated cutting result enables exactly one bounded improvement regardless of QA/full accepted export. Baseline cards are enqueued before improvement so serial CPU search cannot postpone a readily exportable baseline. Existing deadline/work-deadline persist. Real partial production reproduction (`.qa/astra-night/night_partial.py`, exit 0): unresolved QA, partial export missing verdicts, accepted_export_id null, quick baseline and one completed extended25s improvement, 42.5s work budget left, other six files downloadable. Full production baseline/improvement acceptance test updated to v3 contract: baseline C2 validation before scheduling, exactly two cutting jobs, original deadlines, six accepted files; exit 0.

BUG12: `public_facts.actual_solver` prefers accepted canonical module_provenance.cutting.config to historical requested manifest.solver. Separate requested settings preserved by root-owned exporter change. New read-only router `glassflow.modules.platform.accepted_delivery.router` requires root registration under `/api/v1`: GET `/runs/{id}/accepted-result` and `/runs/{id}/accepted-result/archive.zip`. It validates pinned accepted manifest+hashes and archives original bytes without export/solver/validator. Five results live under results/, registry and manifest separately at archive root. Deterministic archive metadata makes repeated archive bytes stable. Protocol tests cover expired budget, newer partial/running state, restart, tampering rejection and forbidden exporter invocation. Targeted 4 tests exit 0; Ruff exit 0. Synthetic storage transport test is not full domain acceptance.
