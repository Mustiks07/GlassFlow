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

## CRM, concrete cards and visible completion

BUG13: reminder editor now lists canonical saved quote revisions and requests live C2 candidates for that saved quote; a piece choice pins its actual version and sends compatibility_ref+compatibility_version. No manual UUID/version entry is required. Recipient remains independent of quote customer. Stale tasks offer an explicit drawer to choose a replacement subject, preserving prior task/history. Active duplicate detection rechecks before reuse and never returns a stale task as a successful new draft. Source errors trigger refresh of selectors.

Added Python DTO SubjectRankRequest/SubjectRanking/SubjectApplication and POST `/crm/subject-rank`: immutable history is filtered by explicitly justified material/KB product group before ranking, includes source_app_id and actual historical group. It never changes contest /crm/rank or its25 app_ids and never uses return labels to suggest a recipient. Unknown group returns no rows with a reason; UI opens general priority only by a separate explicit action. GET `/crm/subject-quotes` reads latest persisted C3 quote revisions through canonical C3 view with current KB stale checks. Dependency: C3 QuoteRevisionRow read-only and intelligence._view; no second quote store.

Concrete sale card descriptions are composed from each matched buyer's activity/source/date, actual material/thickness/full dimensions, applicability hypothesis, dimension assumptions and restrictions. No manually authored five cards.

UI preserves9 sections/fonts/G-mark. Added first-request three-step guidance and an insert-only training example. Accepted result download is visible even during improvement and reload; requested versus actual settings are displayed separately. Public facts action is no longer disabled while running. Unknown services retain known subtotal and unknown total; explicit per-service exclusion creates a guarded new revision, with a safe local clarification text. Basket quantity edit already retains request.processing by copying its existing object. This unpriced_services route still requires integrated C3 DTO/runtime to validate end-to-end.

Checks: targeted CRM+sales19 tests passed before renamed-source regression; added renamed catalog/material names+IDs and renamed application/client IDs regression, now passes. Four injected source-failure tests distinguish expected404/409 stale from503 and unexpected409, with rollback and unchanged versions. `pnpm typecheck`, `pnpm test`37 pass, `pnpm build` exit0 (existing bundle size advisory).

Visible production browser: `GLASSFLOW_E2E_URL=http://127.0.0.1:8093 pnpm exec playwright test --config playwright.night.config.ts` PASS1 in4.1s, real backend and production build. Form → saved quote + R006 → exact compatibility payload → foreign reserve → affected row stale while unrelated row confirms → drawer chooses current R090 → new draft; prior stale remains, historical customer unchanged, no outbound. First attempt timed out at an overstrict exact-label test selector; corrected test locator, no runtime bypass. Screenshot `tests/e2e/evidence/night-product-reminders.png` opened and visually inspected. Own server PID16752 stopped; no other process affected. This is automated functional acceptance, not an unassisted human first-use study.

Next: root integrates/generates authoritative schemas and runs BUG08 two-source release UI plus unknown-services combined runtime. Full/native release acceptance remains with integrator and independent examiner.

## Final product handoff

Local verification also includes C3 f9decc9+b8aa5db (local cherry-pick SHAs bdf77a3/eeee35d); these are already integrated by root and must NOT be cherry-picked again as product changes.

Added permanent real production regression `test_real_partial_qa_does_not_prevent_extended_search_or_downloads`: unresolved QA, one completed extended25 improvement, no deadline renewal or duplicate dispatch, partial status with no accepted export, official geometry validation, byte hashes for every available download. PASS after C3 integration. All20 current CRM/order/reminder/sales targeted tests PASS; Ruff PASS.

C3+UI actual production browser2/2 PASS (latest run7.3s): unknown service subtotal3600/totalnull; form quantity4 revision retains service with subtotal4800/totalnull; reload retains it; explicit per-service exclusion creates revision4800 without automatic confirmation. BUG13 production path passes again. Latest1366×768 viewport screenshot opened and inspected. Servers used only private8093/data; last own PID21616 shut down cleanly. No background helper remains.

BUG08 UI displays independently supplied OPEN/CONTEST source roles, rehearsal/official scope and status; source IDs remain in closed details. Existing items/coherence preserved and64MB ZIP/200MB unpacked text retained. Root-owned backend two-source validation/assembler are not replaced by UI tests. Focused test proves separate source scopes do not claim official acceptance.

Additional quality-certificate regression: query identity includes the generation of canonical stock refresh; old confirmation is hidden during refresh, errors, revalidation and owner conflict. Opening/focus rechecks canonical backend; stock mutation/refetch creates a new certificate query. Focused test proves stale badge cannot survive stock refresh then409 owner rejection. Existing37 frontend tests pass; both new focused tests pass; latest typecheck/build exit0. No generated schema files committed. Source Python DTOs are authoritative; root regenerates after combining.

Root final actions: integrate product commits9ece37f,4c05a0d,af78519 and final checkpoint (not local C3 duplicate commits); register accepted_delivery router (already coordinated), regenerate schemas, verify real two-source ReleaseCheck response and accepted archive in combined runtime/EXE, run full/native checks and independent examiner. External official inputs, human first-use, publication and portal remain separately evidenced by integrator. Product slot is released after final checkpoint.
