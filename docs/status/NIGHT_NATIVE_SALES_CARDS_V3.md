# T48/T49/U03/N01 native sales-card controller — preparation only

New helper `scripts/night_native_sales_cards.py` imports the previously prepared native HTTP controller utilities, not tests or service fixtures. No EXE/browser/solver/provider/database process was started for this task. Only CLI help, Ruff and read-only v4 structural checks ran.

After external GO and final fingerprints, the helper will:

1. Check final EXE SHA256, adjacent ZIP SHA256, commit and source_digest against separately supplied expected values. Require a new private output directory and own port (default 6900). Match both v4 registry files to external expected hashes.
2. Import seven original files through real HTTP, import the reviewed v4 registry, execute an original immutable all-five-module run and preserve its accepted ZIP before any working-card mutation.
3. Make a separate working copy, import v4 there, create a genuine quick/one-worker plan and actually commit it with current inventory versions. Create five working sale cards through the public route. Check full original dimensions/material/ownership/free status and exact three distinct registered buyer names/IDs/entities per card. Independently check each buyer's activity/source/date/material/dimension/tempering limits against the reviewed v4 evidence. Check descriptions contain actual material/thickness/dimensions, buyer evidence, explicit hypothesis and constraints. This is consistency with the supplied public research, not a fresh website visit, purchase demand or outreach.
4. Use the existing public card PATCH route: accept factors exactly 0.30 and 0.70, reject 0.299999 and 0.700001 with FACTOR_OUT_OF_RANGE and no card change. Check final Decimal prices remain within exact 30–70% of full original material valuation after rounding, with at most half-cent rounding error.
5. Reserve one formerly free original covered by a card, GET/recheck old working cards, require stale status/version advance, four remaining ready cards and STALE_CARD on edit. Re-fetch historical immutable accepted ZIP and compare exact SHA256/reference; it must remain available.

Confirmed source gap, reported to integrator: working cards currently have no public positive export adapter. SalesPage only shows “Экспорт разрешен/заблокирован”; sales router exposes generation/list/recheck/edit, while the only CSV exporter is run-owned `/runs/{run_id}/export`. The helper captures live OpenAPI card routes and records working CSV export **not_connected**, never calling a hypothetical route or labeling the historical ZIP as working export. A missing sales-source positive adapter (real HTTP503 CUTTING_SERVICE_UNAVAILABLE) is separately recorded as blocked. Therefore the current controller reports partial acceptance even if all available checks pass. Parent subsequently authorized implementing the missing working export adapter in a separate branch; after that change the controller must be extended to exercise its real positive/stale routes before final acceptance.

Preparation: CLI --help exit0; Ruff check PASS; diff-check PASS. Read-only current v4: 50 exact organizations with source/profile/confirmation, transform `independent-semantic-v4-2026-11-29`. Expected CSV SHA256 `3d66b7e93e095bb7ec2c413e18a0981410664d2dc039b910d62d4dba79217717`; evidence SHA256 `cdb1a61138ffb846cd8153c577a8b2af2376c70ab06ba8d6e5c9fab65fad5be9`. Five original files used alongside the developer concurrency geometry remain unchanged. Actual native statuses **not_run pending GO**.

Prepared command, replacing final EXE identity with integrator-provided values (do not execute against old59):

```powershell
uv run python scripts/night_native_sales_cards.py --exe FINAL_EXE --output .qa/native-final-sales-v1 --expected-commit FINAL_COMMIT --expected-source-digest SOURCE_DIGEST --expected-exe-sha256 EXE_SHA256 --expected-zip-sha256 ZIP_SHA256 --registry-csv C:/Users/User/Documents/ChatGPT/GlassFlow-night-integration/data/buyers/buyers.independent-v4.csv --registry-evidence C:/Users/User/Documents/ChatGPT/GlassFlow-night-integration/data/buyers/evidence.independent-v4.json --expected-registry-csv-sha256 3d66b7e93e095bb7ec2c413e18a0981410664d2dc039b910d62d4dba79217717 --expected-registry-evidence-sha256 cdb1a61138ffb846cd8153c577a8b2af2376c70ab06ba8d6e5c9fab65fad5be9 --port 6900 --seconds 1 --budget 60
```

Separate fresh private output and graceful shutdown are mandatory; no performance isolation or human acceptance is claimed.

## Prepared extension after adapter implementation (still not run)

The independently committed production adapter is `3fade9e` on `codex/night-working-cards-export`, based on root19. This controller now actually targets `POST /sale-cards/export`: initial five current card IDs/versions must return exact six-column UTF-8/CRLF attachment bytes, then public factor edits exactly 0.30/0.70 must each export the newly observed versions and values. A real reservation followed by GET/recheck must cause an explicit JSON409 STALE_CARD with no Content-Disposition and no partial CSV, even using the same read-export key. Request/response fingerprints and separate initial/boundary CSVs are preserved. Historical accepted ZIP is still independently downloaded and compared byte-for-byte. Live OpenAPI must expose the new route; a missing route is no longer accepted as completing the protocol.

Also corrected the controller's stale-card PATCH factor to valid decimal-string syntax `0.50`, ensuring that this check reaches STALE_CARD instead of failing request validation on `.50`. This changes no business source.

Preparation validation after extension: CLI help/Ruff/diff-check PASS. All native statuses remain **not_run pending new final EXE/fingerprints + parent GO**; neither old59 nor any source host was launched by this controller.
