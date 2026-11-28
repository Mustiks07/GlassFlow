# Night product v3

Branch: codex/night-product-v3. Base: 7157484a451ba6c09aad8025ce257426d3186534.

## Reproduction and first fixes

Reproduced original `.qa/astra-night/product_http.py --workflow-only` against production composition (exit 0): changing independent R090 caused selected R006 warehouse check 409 ORDER_STALE; reminder list 409 QUOTE_SOURCE_CHANGED; UI reminder body without compatibility gave 422 while explicit compatibility succeeded. Local JSON remains ignored under .qa.

BUG09: commitments compare saved authoritative quote/customer/price/mapping/selected remnant fields, excluding only live alternative suggestions. New hashes use that projection; legacy saved facts are compared directly. Conflict responses retain advisory alternatives. Own reservation identity/version remains strict. Production test proves second manager reserves alternative, original manager warehouse-check → handover → single U06 using original reservation.

BUG10: only enumerated object-level source errors become durable per-reminder stale + specific code/reason. System failures propagate. Workflow projection follows same rule. Cancellation remains available. Production test proves list/card 200 after KB update, unaffected task confirm, repeat reads unchanged, stale cancellation.

Checks: `uv sync --locked --all-groups` exit 0. `uv run pytest tests/platform/test_night_order_reminders.py tests/platform/test_orders.py tests/crm/test_crm.py -q` 26 pass (initial rerun retained compatibility conflict alternatives). `uv run pytest tests/platform/test_night_order_reminders.py -q` exit 0, 2 pass, normal command without extra PYTHONPATH. Ruff targeted exit 0 after import fix.

Next: independent cutting improvement, accepted bytes archive, canonical quote/remnant selection in UI, subject-specific CRM, concrete cards, explicit unknown-service flow. Root owns exports/platform DTO and registration, regenerates schemas after integration. No external delivery or human first-use acceptance claimed.
