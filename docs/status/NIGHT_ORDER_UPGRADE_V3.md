# Runtime92 order seal compatibility

Base: immutable root1a0d65f; isolated branch codex/night-order-upgrade in GlassFlow-night-run-discovery. Root worktree and its full suite were not changed. Implementation was authorized after reporting the actual reproduced cause.

## Confirmed before-fix reproduction

Started the true original EXE at Genezis/dist/GlassFlow-next-92beb00-r4/GlassFlow.exe with new private data on8096. Build92beb00ba8f7848c9a6cf95f6d22285eaa8c1098; EXE SHA2563970e6a2ff03bf30e73fbc31266f16e5618d9d1639319b3fe53831efac7b822e. Public HTTP created the1988 quote, confirmed order, active R006 reservation and warehouse document/PDF. API shutdown was graceful, exit0. Only then copied the stopped private directory, without database mutations, and opened source1a0 on that copy.

Old raw facts hash equals stored seal029c8492ffc77a870d28bedb420f483a12e74d14c6df72e0ff98a03e7ee2a76d. New typed dump hash a5b19cac0a526fd3258c6a8e7ceb3539d21ec61acfb2c233cecc42ab38bdb743 differs. Removing ONLY the added empty quote.processing.unpriced_services reproduces the exact old seal. All full typed authoritative saved/current facts were equal. Before fix: new warehouse document409 ISSUE_SOURCE_STALE, GET changed valid order to durable stale, warehouse-check409 ORDER_STALE. Existing historical warehouse PDF remained200. Original EXE and stopped private DB hashes did not change. Evidence: .qa/order-upgrade/before-fix/report.json.

## Narrow correction

Only backend/glassflow/modules/platform/orders.py changed in production. valid_facts_seals provides a single exact supported seal set: existing full/authoritative forms, plus the same forms with ONLY empty processing.unpriced_services removed. Nonempty services and every other default remain in the hash. No exclude_unset, raw-field waiver or unconditional legacy acceptance. same_authoritative_facts still compares all typed authoritative values and recheck now uses that shared helper, so workflow and warehouse-document callers use the same rule. Ownership, price, selected dimensions/version, mapping and reservation checks remain strict. Legacy seal survives subsequent saves that explicitly serialize the default[]. Existing stale records from a previously bad run are not silently revived; tests use a fresh copy of stopped92 data.

## Verified after fix

On a NEW copy of the stopped actual92 DB: warehouse document/PDF before GET200; queue WAREHOUSE_CHECK_REQUIRED; GET remains confirmed with original seal/reservation. Warehouse-check persists version4/checked and serializes default[]. Repeated GET, new PDF and queue HANDOVER_REQUIRED succeed. After source restart: GET/PDF remain valid. Handover uses the same92 reservation, U06 succeeds once, replay returns the same usage_id, summary confirmation_count1 and R006 consumed. This is automated software execution evidence, not human glass manufacturing. On a separate fresh stopped92 copy, changing quote customer through normal revise API causes QUOTE_CUSTOMER_MISMATCH and warehouse409. PDFs were parsed as1-page documents with the requested450/370 dimensions.

34 targeted tests PASS:18 existing order tests+4 neighboring production reminder/order tests+12 new migration-seal tests. New tests use the exact actual92 captured order JSON (invented private test customer only) and verify repeated serialization, tampered total/hash/nonempty services/other absent default, customer/price/current version/dimensions/mapping, advisory alternatives and strict reservation owner. Ruff and git diff --check PASS. No full1a0 suite or old EXE pass is claimed as evidence for the fixed frozen runtime.

## Repeat on the actual final fixed EXE

Versioned executable test protocol: tests/platform/night_legacy_upgrade_protocol.py. It copies the old directory into a required fresh output, uses normal production HTTP, gracefully restarts its owned host, checks PDFs/queue/order/save/reopen/U06 replay and separate API owner negative. It imports no test services and performs no DB mutation. Original data and executable hashes are guarded.

Stopped private old92 data (preserve unchanged):
C:/Users/User/Documents/ChatGPT/GlassFlow-night-run-discovery/.qa/order-upgrade/before-fix/old92-data
DB SHA25692cd4eea8276a77ab890bcfbdf130e285acc1ab87c7988851c0a75471aab1aad.

From the merged final checkout:
`uv run python tests/platform/night_legacy_upgrade_protocol.py --old-data C:/Users/User/Documents/ChatGPT/GlassFlow-night-run-discovery/.qa/order-upgrade/before-fix/old92-data --output .qa/final-native-legacy92-v1 --exe <actual-new-fixed-GlassFlow.exe> --port 6897`

Without --exe, the same protocol tests current source composition. The versioned source protocol PASS is .qa/order-upgrade/after-fix-versioned-protocol-v1/report.json (source API, NOT frozen). Earlier source run also passed at .qa/order-upgrade/after-fix-source-v1. No private host remains. Root next step: merge this narrow patch after immutable suite completes, run its targeted/full checks for the exact new candidate, build and execute the final frozen protocol above. Native fixed-EXE acceptance remains not_run until then.
