# Server discovery of saved accepted runs

Base: root b2df5f1, isolated worktree GlassFlow-night-run-discovery, branch codex/night-run-discovery. No duplicate C3 history. Defaults900/reserve60 are preserved.

Before-fix reproduction: real TCP8094 production UI and backend, one unified quick1s run with reviewed independent-v3 buyers, followed by a newer genuine CRM-only partial export. Accepted API200 and six pinned CSVs exist. Brand-new Chromium context has lastRunIds={}, UI says «Прогон еще не запускался» and exposes zero «Скачать готовый результат» links. Evidence .qa/discovery/{seed.json,before.json,before.png}. Own server PID19424 stopped before the integrator quiet benchmark window. No frozen EXE or root6859 used.

Backend checkpoint: additive Python SavedRunSummary/DatasetRuns DTOs and GET /datasets/{dataset_id}/runs on the existing accepted_delivery router (no registration change needed). Dataset must exist. SQL limits rows to the exact run snapshot or its explicit source_dataset_id; no workspace ancestry or foreign dataset leakage. Date comes from persisted run data, with earliest DB JobRow timestamp fallback for legacy rows. Sorted newest first; earlier accepted refs retained alongside newer partial attempts. Listing is discovery, not a hash-validation claim: opening still calls the canonical accepted-byte passport/integrity path.

Small DB scope/integrity test1PASS, RuffPASS. This test uses explicitly synthetic persisted run rows and starts no solver; the before-fix browser reproduction used actual production results. DTO/schema generation belongs to root after cherry-pick.

Next: finish UI picker/cache authority/accepted fallback, build, then restart the same private DB on a new port8095 and prove the old accepted CSV hashes and archive remain reachable in a fresh browser. Final UI/browser evidence not yet claimed at this checkpoint.
