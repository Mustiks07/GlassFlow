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

## Final materials support — waiting for real new OPEN series

Root candidate currently announced as runtime5ba00d2; no new OPEN run/series was supplied to this subtask. Production/runtime/README were not edited. No services, heavy solve or network request was started; no PDF/final material was replaced.

Assumptions reviewed read-only at root: docs/economics/NIGHT_V3_SCENARIO_ASSUMPTIONS.json, SHA2560f569ccb833637519db54b5dae85f4d7b4a56981f553ae9aefe6c03dd02f3ba8. Earlier past-tense “реализовано50%” was reported to root; current wording starts “Гипотеза”. Fraction0.5 means half of the IMPROVEMENT over a comparable real OPEN baseline, not half of all material and not observed demand/profit. Sensitivity0–100% must keep the negative low scenario visible. assumed_saved_seconds=null; labor_capacity_value_tg must remain null and labor_status=not_included. hourly_rate/monthly_operations0 are inactive placeholders, not measured zeros.50,000implementation and5,000monthlysupport are explicit budget hypotheses, not KSM invoices or measured work. AI/hosting0 belongs to the stated local/no-external-call scenario; actual provider configuration must be checked before asserting that description.

Optional helper (ignored local file, not production):

C:/Users/User/Documents/ChatGPT/GlassFlow-night-delivery/.qa/helpers/prepare_night_materials.py

--repo ROOT --series ACTUAL_OPEN_SERIES_DIRECTORY --output NEW_DIRECTORY [--assumptions ROOT/docs/economics/NIGHT_V3_SCENARIO_ASSUMPTIONS.json] [--contest-export ACTUAL_REHEARSAL_DOWNLOADS]

Reads only actual passed series/accepted downloaded bytes, validates exact runtime/plan refs and current DTO, writes projection-request.json, release-descriptor.json and materials-preflight.json into a NEW directory. No API call or projection creation. examples_source=open. Optional --public-facts ACTUAL_OPEN_FACTS --projection ACTUAL_API_PROJECTION_OR_REPORT_EVIDENCE [--contest-public-facts ACTUAL_CONTEST_FACTS] also emits report-evidence-input.json after canonical for_manifest/identity checks. Requires genuine examples-readable-evidence.json. CONTEST helper role is rehearsal only; it never creates official provenance. No keys/config secrets are read or exported.

Verification: helper --help PASS; read-only preflight and full-evidence reconstruction on recorded92series PASS with new local output, explicitly historical/nonacceptance. Ruff helper PASS. Existing series/PDF/export bytes remained untouched; no newly claimed native result.

Exact commands once root has ACTUAL NEW series and its matching DB/EXE (run from integrated root; all paths below must be assigned to real inputs/new outputs):

1. Offline request/descriptor preflight, safe before starting services:

`uv run python C:/Users/User/Documents/ChatGPT/GlassFlow-night-delivery/.qa/helpers/prepare_night_materials.py --repo . --series $nightSeries --output $nightPrepared --assumptions docs/economics/NIGHT_V3_SCENARIO_ASSUMPTIONS.json`

Add --contest-export $nightContest only for actual accepted rehearsal bytes. This does not render/attest final PDFs.

2. Current canonical series→API projection→economics/examples builder (root executes after runtime/series freeze, with the exact series database and unused port):

`uv run python scripts/prepare_next_stage_reports.py --exe $nightExe --data $nightData --series $nightSeries --output $nightReports --font C:/Windows/Fonts/arial.ttf --port 20163 --assumptions docs/economics/NIGHT_V3_SCENARIO_ASSUMPTIONS.json`

This existing tool starts/stops the exact EXE and writes new series/final-report-input.json, series/public-facts.json and series/examples-readable-evidence.json, refusing existing output/evidence. Do not run against another DB or an already-final protected series. It uses selected OPEN manifest for BOTH economics and examples; keep descriptor examples_source=open. With the current build_reports.py, --only all expects projection bound to evidence.manifest, so substituting a CONTEST examples manifest would fail the OPEN projection guard. A separate render/composition would be needed for contest examples; no production change proposed.

3. If actual facts/projection have already been exported, the read-only helper can assemble evidence and the ordinary builder renders from it into a NEW report directory:

`uv run python C:/Users/User/Documents/ChatGPT/GlassFlow-night-delivery/.qa/helpers/prepare_night_materials.py --repo . --series $nightSeries --output $nightPreparedWithEvidence --public-facts $nightOpenFacts --projection $nightProjectionEvidence --assumptions docs/economics/NIGHT_V3_SCENARIO_ASSUMPTIONS.json`

For dual rehearsal add --contest-export $nightContest --contest-public-facts $nightContestFacts. Then:

`uv run python scripts/build_reports.py --evidence $nightPreparedWithEvidence/report-evidence-input.json --output $nightReportsNew --font C:/Windows/Fonts/arial.ttf --only all`

After rendering, inspect actual PDF page images/cyrillic/figures/layout, economics exactly1page, examples>=3eachcutting/assistant/reminders/quality, plus exact PDF hashes and declared sources. Only after actual visual review record report-build.json visual_review=passed; don't pre-attest via helper. README must contain separate checked OPEN and CONTEST facts blocks if CONTEST exists. Helper does not edit README.

4. New shipping output only:

`uv run python scripts/assemble_release.py --descriptor $nightPrepared/release-descriptor.json --open-export $nightSeries/selected/downloaded --reports $nightReports --readme $nightReviewedReadme --output $nightRelease --team Vtiposhniki --windows-bundle $nightExactWindowsDirectory`

For real rehearsal add --export $nightContest and use descriptor prepared with that contest. report-evidence must include actual contest_public_facts as well as OPEN public_facts. Before official provenance closed_run stays empty; rehearsal outputs go rehearsal_run, current root buyers come from CONTEST. Windows/code digest must match accepted runtime; reports visual review and strict final tree scan remain mandatory. Official receipt/Drivecreation/portal/guestacceptance are not performed here.

Next exact step: receive actual new passed series directory, exact runtime build stamp/EXE directory, series DB and accepted rehearsal snapshot if available; read-only validate those pins, then prepare only NEW reviewable materials under root's coordination.

## Buyer source correction B34 — new v4 files only

Created data/buyers/buyers.independent-v4.csv and evidence.independent-v4.json. v3 originals preserved byte-for-byte. CSV changed exactly one row/B34: url, source_url and conditional why only. Name/city/category/score54 unchanged; evidence applications[] retained, no new compatibility/demand claim. Other49CSVrows remain byte-exact; other49evidence records deep-equal, their prior review dates retained.

Primary public menu https://marrone-rosso.kamiqr.com/menu/basic read through web and direct unauthenticated HTTPS GET:200,text/html,60285bytes, responseSHA2566f0da030f45fcd24364d454c01d381d63f04c58104457820fb6cae7598596e5e, checked2026-11-29T04:12:42.034652+05:00. It self-publishes Marrone Rosso, coffee profile and MEGA Silk Way/KabanbayBatyr62 address; embedded2gis URL names astana. Map webfetch returned410, so not counted as an independently opened/verified source. No contacts copied into new evidence. Public menu/address does not prove physical operation today, procurement, sales or consent to buy.

Old sxodim page visibly had primary address Republic10; observed publication date31.01.2022, rather than the2021 date in the incoming defect description. It also historically mentions MEGA. No new assertion of closure was inferred from that old directory; current primary menu replaces it. No outreach or messages.

Hashes:

- v3 CSV708b1157e5569426d8b783139eea0aee5cf992398e8bcf1d0e01b9817703fa1e unchanged.
- v3 evidence8d89f4c985627500fd39ad1bb0f8ea81b9ac5b868d81924bf6a6014093f92e97 unchanged.
- v4 CSV3d66b7e93e095bb7ec2c413e18a0981410664d2dc039b910d62d4dba79217717.
- v4 evidence89a251fd15dfb1846be73837f4260da484b295be8b292a7168661f2c20a722f6.
- Expected content-derived registry version if imported:75bc3a2d071267fe69efe5f20018105ecc265543dc82c1a8576607f4833c8525.

Validation:50unique rows/IDs,49Astana,9categories, exact7columns/UTF8-noBOM; Buyer and BuyerApplicationEvidence DTO validation, evidence CSVcity/source/date consistency, validated_csv_sha256, strict artifact guard, one-row/49unchanged invariants PASS. These are static/source checks, not native import/matching/export acceptance. Root quiet OPEN600 using v3 was not touched. No services/native/solver started; no shared scripts/runtime/README changed.

Raw page/HTTP metadata and exact delta summary retained separately under ignored .qa/buyers-v4/. Root should import v4 only into a NEW rehearsal/CONTEST registry and bind its own five cards/manifest; preserve OPEN historical v3 registry inside open_run. New v4 files require subsequent real app import/rehearsal validation by root.

## Staged projection capture → seed → joint facts → one PDF render

Adapted only ignored .qa/helpers/prepare_night_materials.py; production/shared scripts/runtime/README untouched. Operator instructions: .qa/helpers/NIGHT_MATERIALS_STAGES.txt. Helper SHA2562cbc25562b4324224095fe0df35c5db340c900d3090b545a96ce1e7b5dc68bd5.

New explicit --capture-open mode: --repo ROOT --series actualpassedOPEN --output NEW --exe EXACT --data originalOPENprivateDB --port20163. It checks exact frozen stamp and quiescent existing store, uses actual accepted manifest/public-facts, API POST projection with stable idempotency key, GETs persisted snapshot, then gracefully shuts down only its owned EXE. No PDF/solver/newrun/export. Success seed marker is written only after clean exit/no launch-WAL state; database hash recorded. No forced process termination fallback. Default helper mode remains file-only.

Root must then call existing night_rehearsal.py --seed-data-from-stopped OPEN_DB --data NEW_REHEARSAL_DB --output NEW_REHEARSAL_OUTPUT --exe SAME --port19893 --seconds25. This root-owned script copies full quiescent store including projection and accepted exports; do not pre-copy into the fresh data path. Check current DBhash against open-capture.json before seed.

After actual rehearsalPASS/process exit, new --capture-contest mode takes --open-capture OPEN_CAPTURE --contest-export REHEARSAL_OUTPUT/downloaded --readable-evidence OPEN_SERIES/examples-readable-evidence.json and exact EXE/existing seeded rehearsalDB. It GETs both manifests/facts and original projection from the SAME store; checks exact preservation/current assumptions/refs; gracefully stops; writes combined report-evidence-input.json plus descriptor/facts/projection snapshots to NEW output. It creates no projection or PDF. Evidence examples/manifest/economics remain OPEN, contest_public_facts points to rehearsal. Actual readable auxiliary evidence can be prepared with existing prepare_audit_examples.py without touching raw series bytes.

Only then root runs build_reports.py --evidence COMBINED/report-evidence-input.json --output NEW_FINAL_REPORTS --font C:/Windows/Fonts/arial.ttf --only all once, followed by actual page rendering/visual review. Full commands and guards are in the ignored operator text above.

Validation of this adaptation: --help/AST syntax/Ruff PASS only. Capture modes were NOT executed, no HTTP/native/CPU solver run started. Active output/night-open-final-v2 series/runtime59fda remains undisturbed. First actual capture/seed/combined facts results must be recorded by root after quiet completion; no final acceptance is claimed.

## T31/T41 preparation checkpoint — execution waits for root GO

Prepared only; no native/HTTP/solver/training/provider run. Helper .qa/helpers/night_independent_t31_t41.py (ignored/private), SHA256b092a1ed56e527b45e09fd483e294751fd92fbbf8d43e9f253d4357474048566. Exact operator commands: .qa/helpers/NIGHT_T31_T41_STAGES.txt. New private source preparation .qa/independent-t31-t41-prepared-v1, no user final material overwritten.

T31 froze18 genuinely rephrased original questions, new opaque IDs and deterministic shuffled order BEFORE any execution. Questions SHA256331449c731119561741279c75a05b0da146172ff2d6e57f57b398d9797ddca98; freezeSHA256014bf12994dee49962dc34e15a9c941ce2ba91e76c9b1f59d8150587d634717c. Original KEY remapped only id/question columns to those18, retained outside runtime payload under offline_evaluation. Runtime gets only seven allowed input files, with return label stripped from applications; KEY never imported. After GO helper requires exact EXE/source SHA pins, NEW private data/output, port20182, local_limited unified five-module run; it verifies actual accepted answer bytes/18IDs, gracefully stops owned EXE, then calls unchanged organizer selfcheck on actual exported answers and remapped KEY. Report retains coarse selfcheck score/possible semantic limitations; no official hidden score or automaticPASS. Answers are never hardcoded/post-edited. Shared OS account provides no hostile isolation guarantee; payload/context separation recorded.

T41 reviewed real CRM evaluation.py/competition.py/service.py and scripts/evaluate_crm.py/compete_crm.py. Existing evaluation has outer client-group5, temporal purge60-day90/110/130 and training-only inner GroupKFold C/preprocessing. Final all-data logistic artifact in evaluate.py is candidate-only, not held-out evidence. Prepared reproduction uses existing compete_crm CLI once, then independently recomputes raw-label precision/counts/app-ID overlap/client overlap/chronology/purge/trainfit hashes/test-only25 selections and baseline sorting. Temporal client overlap is explicitly reported; group disjointness and time-window purge are distinct checks. Random/leave-manager-out remain diagnostic. All700 have been seen historically: these are reused-data internal holdouts, not new independent blind control. Existing reference-v1 remains, no promotion.

T41 protocol SHA256678c37023f2166b6008e9e8e5f5a8f181fbec143a434436bd6e19e98c83691e8. Input/protocol/CRMimplementation SHA pins recorded before replay. Actual label name differs from legacy forbidden-feature alias in JSON protocol, but positive allowed-feature whitelist omits both; no feature leak inferred from alias alone.

Validation now: file-only prepare assertions18/IDs/shuffle/KEYremap/700distinctappIDs, preparedhash verification, Ruff PASS. Independent checker tested ONLY against historical18-split report to validate checker, not to claim a fresh T41 result. No production/runtime/sharedscript/README changes. Next: wait root exactfreeze/GO, then run T31 and T41 sequentially with NEW outputs and attach actual results; preparation alone closes neither acceptance row.

## V4 URL availability — canonical checkout diagnostic

Executed anonymous automatic availability only: all100 URL cells across50v4 organizations, deduplicated to63 HTTPS GETs; TLSverify=True/trust_env=False, no verify=False/auth/registration/messages. Elapsed6.625s.61HTTP200 and2HTTP403 access restrictions. url-column48HTTP200+2restricted; source_url-column50HTTP200. No actual404/410, TLS/connection/timeout, cross-host final redirect or soft404-title candidate occurred. HTTP200 is not semantic acceptance of identity/city/operation/procurement. Existing independent semantic10sample was NOT repeated.

403URLs: https://www.rixos.com/hotel-resort/rixos-president-astana (Cloudflare challenge), https://www.starbucks.com.kz/ (Vercel security checkpoint). Their source_url pages on all.accor.com and sxodim.com returned200. These are automatic-access limitations, not proof of closure/nonexistence. No confirmed new source defect requiring registry changes was established in this availability scope; v4/source/runtime/final artifacts unchanged.

Input authority rechecked: CSV3d66b7e93e095bb7ec2c413e18a0981410664d2dc039b910d62d4dba79217717; canonical Git-checkout evidencecdb1a61138ffb846cd8153c577a8b2af2376c70ab06ba8d6e5c9fab65fad5be9. Previous89a251... referred to pre-commit CRLF raw bytes and is not substituted for the current canonical file. Current content-derived registry version is4b95030f960a6d9c8cd078ad9a6e1acb445e11f92356941d4078ca2b0b6ece2e, superseding the earlier pre-commit-byte calculation75bc3... for current imports.

New ignored QA output .qa/buyers-v4-url-availability-v1/. Public-safe separately hashed copies:

- availability-public.json SHA256327e53503b114d335a6e03c36d2be9a26e0e4c1d39f9c45d8002934cd08b8393.
- AVAILABILITY_PUBLIC.md SHA256f2b3f7bab668ef3ed650475632fd0cfe7995f6ee211c4c1daceefa3890f85fa7.
- public-report-manifest.json records actual safe copy and internal raw report hashes. Original internal availability.json preserved; public copy omits page titles/person/contact text and contains no cookies, response headers, HTML, tokens, contacts or local paths. Strict artifact safety guard PASS on both public files. All captured bodies were below2MB; body hashes describe actual received content.

Helper .qa/helpers/check_v4_url_availability.py RuffPASS. No native/HTTP-localhost/model/training/solver operation was run; only public internetGETs. T31/T41 prepared questions/protocols were not changed or adapted to new runtime behavior. Current T31 question/freeze hashes remain the frozen331449c.../014bf129... values. Next: retain two availability restrictions distinctly; await exact EXE/GO for prepared T31/T41 and final candidate evidence.

## T41 actual GO execution — source/offline CRM only

Root explicitly authorized T41 only. Executed prepared helper run-t41 --go against the real original700 CSV with existing scripts/compete_crm.py, OMP/BLAS/MKL/threadpoolctl limits1. NEW root output: output/night-t41-holdout-reproduction-v1. CLIexit0; independent raw-data audit passed18splits,8primary. No T31/native/HTTP/provider run. No production policy/model changed.

Source Git recorded at execution c3ea8439235a384e712e8b01087e369a8f1a925f. Original700input SHA2567df1c35f78f2d83dabb0ff6fa6d564f4ba0553b13e4348da2179c8f037bf4363. CRM/protocol source hashes matched preparation before and after execution:

- evaluation.py340e9801c8dc8b851bdcdcaf51f2aba17cc11b4a95102a38fbbb3e099d7a4b89.
- competition.py6e408996219033111cedf8dab84ad8cf48dd1c48e76fb531b4aabd613aa83f42.
- service.py71ce315d518e8a5e43015d83a9cabf0c925ef406d97b33d65b00556f20605ff5.
- scripts/compete_crm.py3b5a2099951484150a543d3cbfc61a7ee1345d2c86f70125c480edd105503c91.
- A02_PROTOCOL.json273db06f355d8a7612004ee1b3cd394fdf8eba6dd8961acc80de2b7cf7f83003.

Client-group train/test counts:478/222,466/234,493/207,501/199,476/224; clientoverlap0 for all five. Chronological day90/110/130 train136/227/318,test291/201/110,purged273/272/272; maxtrain29/49/69 plus60 is strictly before firsttest90/110/130. Temporal clientoverlap75/83/69 is explicitly NOT0, so those folds are not described as client-disjoint. Every test-only candidate selected25 distinctappIDs, all precision values independently recomputed from raw labels; baseline stable sorting and fit-train-ID hashes/feature whitelist verified.

Primary8 meanPrecision@25: reference0.750; reference-no-manager0.765; logistic-manager0.730; logistic-no-manager0.745. Day90 reference19/25=.76 vs8/25=.32 for bothlogistic. All candidates fail preregistered reused-data promotion gates; no independent unseen control exists. reference-v1/promotedfalse retained. This is a reproduced internal holdout on historically reused open700, NOT new blind evidence, native acceptance or official points.

Additionally executed ONE existing real source regression with threads1:
`uv run pytest tests/crm/test_competition.py::test_a02_test_labels_and_manager_ids_do_not_leak_into_no_manager_candidate -q --junitxml output/night-t41-holdout-reproduction-v1/train-only-leakage-regression.xml`
1PASS/exit0: first group fold, testlabel flips preserve selections/C; numeric scaler fitted to outer train; no-manager variants invariant to manager rename. Scope is that regression, not all conceivable datasets. Remaining real folds have code-flow/fit-ID/partition verification, no universal leakage theorem claimed.

Artifacts: a02-comparison.json(actualCLI), independent-checks.json(raw-label audit), train-only-leakage-regression.xml, reproduction-manifest.json(source/module/version/thread/hash pins), T41_REPRODUCTION_PUBLIC.md(8fold table/limits). ManifestSHA321c9b8c17a6d28e9a7706b476003c1102e997231f57d01fc42ea55bfe2db939; publicMD SHA3cf3e382acb62db0233dae8e352d4610526150c80c51bcd693746358689d8377. Both manifest/publicMD strict artifact safety PASS. Later compare final delivered CRM module hashes before claiming the shipped EXE contains the reproduced implementation; native_runtime_sha remains null here.

T31questions331449c.../freeze014bf129... still byte-identical, remappedKEY untouched and no T31 execution. Next: root attaches source-scoped T41 evidence; await separately authorized exact native T31 GO and final EXE fingerprints.
