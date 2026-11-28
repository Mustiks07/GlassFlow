# NIGHT DELIVERY v3

Owner: delivery subagent. Branch `codex/night-delivery-v3`, isolated delivery worktree.
Base `72eb34e`; integrated root contract checkpoint `0fbc03a` before implementation checks.
Author: existing Mustiks07 git identity. No push/publication/native build/benchmark/full suite was run here.

Implemented checkpoint:

- `scripts/assemble_release.py` accepts `--descriptor --open-export` and optional CONTEST `--export`, retaining positional Python legacy/single-run layout. Monthly projection verifies against OPEN; example manifest is exactly the declared source; each README role has its own checked facts block. Runtime digest/assets, common materials/KB, root registry, CSV schemas/hashes/cardinality remain strict. Distinct orders/registries are supported. Historical OPEN buyers remain inside open_run; root buyers come from CONTEST (OPEN when CONTEST is absent). Rehearsal CSVs go to rehearsal_run. closed_run remains empty before official provenance. Official receipt/time/source checks use the root helper; closed_run_id is emitted only for official_closed.
- Code shipping is an explicit build-input/public-doc selection. Internal tracked docs/reviews/status/release QA history is excluded. Sources, locks, frontend assets, packaging, scripts, licenses, original input case/specification bytes remain available. Evaluation KEY files remain private. Build digest and every pinned code/asset hash are checked against accepted sources.
- `backend/glassflow/core/artifact_safety.py` exports `artifact_findings(name, content) -> list[str]`, `normalized_public_text(text)`, `safe_artifact_name(name)`, and the unchanged exact certifi CA hash. Shared checks cover known Gemini/OpenRouter/OpenAI/GitHub/AWS/Slack credentials, private key headers, private runtime state, local user paths (UTF8/JSON/UTF16), PDF extracted text/metadata and bounded nested ZIP members. Credentials are never echoed, including in filenames. Existing 64 MB ZIP / 200 MB expansion limits were not enlarged; nested archives reject unsafe/duplicate paths and symlinks. Exact certifi public CA is still the only PEM exemption.
- `scripts/scan_release.py` calls shared guards over the actual final tree and rejects symlinks. Assembler scans after creating release-manifest and public evidence metadata; checks exact final file hashes before atomic publication into a new destination. Existing destination is refused.
- Normalized public report/doc copies have separate raw/public SHA256 and explicit copy status in public-evidence-copies.json. Raw internal evidence and user originals are not overwritten. report-build references the actual public evidence copy hash; original report/build hashes remain independently recorded. PDFs stay byte-exact.

Validation, exit 0:

`$env:PYTHONPATH='backend'; & <integration-venv>/Scripts/python.exe -m pytest tests/platform/test_night_delivery_v3.py tests/platform/test_release_guards.py tests/test_release_additions.py -q`

36 PASS. Focused regressions assemble actual recorded differing OPEN/CONTEST CSV/PDF cohorts with an explicitly synthetic small source pin fixture (not a new native acceptance claim); confirm registry/order separation, original economics bytes, empty prepublication closed_run, OPEN-only package, legacy layout, future official receipt rejection, wrong registry/digest refusal, final Windows private-state/path rejection, compressed PDF/ZIP paths, public/raw evidence hashes and byte-exact original case/spec copying.

`& <integration-venv>/Scripts/python.exe -m ruff check scripts/assemble_release.py scripts/scan_release.py backend/glassflow/core/artifact_safety.py tests/platform/test_night_delivery_v3.py`

PASS. Read-only scan of 359 curated tracked source files: zero findings in non-doc code/assets/original inputs. Public docs are normalized separately. This is a source selection diagnostic, not a final release scan.

Integration handoff:

1. Root should cherry-pick delivery implementation commit onto current root. Hook shared artifact_findings into legacy and dual runtime release_check branches (owned by root). The shared helper adds runtime source bytes: rebuild/freeze and regenerate accepted runtime runs afterward.
2. Assemble into a new path: `uv run python scripts/assemble_release.py --descriptor <release-descriptor.json> --open-export <accepted-open-dir> --export <accepted-contest-dir> --reports <reviewed-reports-dir> --readme <reviewed-release-readme> --output <NEW-dir> --team Vtiposhniki [--windows-bundle <exact-native-dir>]`. For OPEN-only omit --export and set contest_source=null.
3. Fresh final candidate/native reports/code ZIP endpoint check, native launch, guest-download and official operator provenance are root/final acceptance work. No official input, Drive creation time, portal submission, clean-human-machine launch, measured commercial effect or full rubric acceptance is claimed here.

Known limits: scanner checks known credential signatures/private-state filenames and text-based local paths, not arbitrary undisclosed secrets or OCR of screenshots. Native binary source paths are intentionally not exempt; the final scanner may reveal build-environment contamination requiring a reproducible rebuild. Existing final user materials must remain protected; every actual assembly target must be a new directory.

## Acceptance matrix DRAFT checkpoint

Prepared docs/acceptance/NIGHT_V3_MATRIX.json and NIGHT_V3_MATRIX.md; source coverage/specification were not modified. Exactly 66R + 67T + 9F =142 core; 7U +19N +6D =32 extensions; nine rubric criteria with total weight100, all183 rows. Current status166 not_run/17blocked/0PASS. Each row has concrete implementation paths, scoped source/native/browser/manual/live or linked full-row protocols, owner, next_action, runtime_sha=null and empty evidence. Observed root HEAD is only a draft observation, never frozen runtime acceptance. Historical N decisions are context, including NO_PROMOTION/deferred/human observation. Official10:00/11:00/12:00, registration, cleanWindows, realpairedtimings and live model proof remain external dependencies.

Validation: schema/counts/exactR/T/F/U/N/D-ID sets, all implementation paths and source pytest target paths exist; source document SHA256 recorded. All passed. No product/full suite/native test was run in this docs-only checkpoint. Matrix MD contains a reproducible standalone validation command. Root attaches actual final reports and independent judge later.

Read-only historical scan: prior GlassFlow-next-92beb00-r4 tree,1427files,139.640s,114findings:102localuserpaths+12forbiddenmigrationpycache. Knowncredentialpatterns0hits; no claim of arbitrary secret absence. EXE hash3970e6a2ff03bf30e73fbc31266f16e5618d9d1639319b3fe53831efac7b822e. No original bytes changed. Redacted diagnostic saved to original workspace output/night-integration-2026-11-29/historical-scanner-diagnostic-v3.json. This is not acceptance of old or new binary. Root requested scanner performance follow-up: remove eager UTF16/text re-encoding while preserving all detection, exactcertifi and64MB/200MBlimits; C2 owns packaging/vendor-path remediation.

## Scanner performance checkpoint after matrix 459b51c

Root requested a separate runtime performance patch before candidate freeze. Only shared artifact_safety.py, new focused scanner tests and this status changed; packaging/vendor metadata remediation stays with C2.

Replaced full-file UTF8 plus both UTF16 decodes and repeated per-pattern re-encoding with bounded1MiB byte-signature windows,64-byte overlap and<=1024-byte candidate decoding. Path anchors inspect UTF8/UTF16 LE/BE, Unicode usernames, JSON doubled backslashes and arbitrary-length separators. Token boundaries are preserved; odd-byte embedded UTF16 is additionally checked. PDF extracted text/metadata is still scanned page by page. No binary allowlist, dropped bytes/signatures, private-state changes, CA weakening or ZIP64MB/200MB limit changes.

First broad new boundary run caught a prototype offset1 UTF16 alignment defect; corrected before commit. Final focused command:

`$env:PYTHONPATH='backend'; & <integration-venv>/Scripts/python.exe -m pytest tests/platform/test_artifact_safety_performance.py tests/platform/test_night_delivery_v3.py tests/platform/test_release_guards.py tests/test_release_additions.py -q --tb=short`

134PASS (98new signature/encoding/boundary/Unicode/long-separator/symbol tests +36prior release regressions). Ruff for helper/new tests PASS. No full suite/build/benchmark was run. Runtime API scan integration regressions owned by root must be repeated after cherry-pick.

Read-only same historical1427-file frozen tree: baseline139.640s; final13.016s (10.728x). EXACT ordered114findings identical (102localpaths+12migrationpycache); same EXE SHA3970e6a2ff03bf30e73fbc31266f16e5618d9d1639319b3fe53831efac7b822e; raw bytes unchanged. Intermediate prototype14.188s retained separately; final report originalworkspace output/night-integration-2026-11-29/historical-scanner-performance-final-v3.json. This is scanner equivalence/performance evidence, not native/product acceptance. Existing vendor paths still fail strict guards; no exemptions were added. Source helper changes runtime digest; final candidate needs rebuild/appropriate accepted runs/native checks after integration.
