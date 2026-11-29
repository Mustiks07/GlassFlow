# Working sale-card CSV adapter

Own branch/worktree: `codex/night-working-cards-export`, `GlassFlow-night-working-cards`, based on immutable integrator `19d1d1d`. Root worktree unchanged. Parent explicitly authorized sales DTO/backend/UI/domain tests after confirming the missing mandatory export adapter.

`POST /api/v1/sale-cards/export` takes Python `SaleCardsExportRequest`: `{dataset_id, cards: [{card_id, expected_version}]}`. Exactly five unique card IDs, strict nonnegative integer versions. This read-only POST uses current checks every time; Idempotency-Key cannot replay a cached formerly valid CSV. No exporter/router registration changes outside the already registered sales router.

One `cutting.uow.read_session` issues actual SQLite `BEGIN` before the first domain SELECT. The endpoint never calls mutating `recheck_card`. It requires a working dataset, exact saved card versions/status, five distinct original remnants, one plan/revision/registry, current committed plan and independent C2 validity. Committed C2 validation does not flush draft statuses. It verifies full original geometry/material, live free ownership/version and source origin, verified registry, current matching snapshot, three different exact names/IDs and full current BuyerMatch evidence/constraints. Exact Decimal price must match existing canonical card pricing. Title/description must match canonical current physical and primary-buyer facts. Any failure returns JSON error before Response/CSV construction, never a partial CSV.

CSV uses existing `platform.exports.csv_bytes('sale_cards.csv', rows)`: same six columns, UTF-8 without BOM, CRLF, round-trip check; attachment named `GlassFlow-working-sale-cards.csv`. No changes to immutable accepted export code, files, manifests or ZIP routes.

Existing buyer edit had left description referring to the former primary buyer. Shared pure `card_description` now serves generation, top-three edit and export validation; a public buyer edit keeps its displayed/exported explanation in agreement without changing pricing, geometry or ownership.

SalesPage includes actual “Скачать рабочие карточки CSV”, separate from contest delivery. It sends selected IDs/versions and downloads only the successful server Blob. Five newly generated cards are selected; explicit checkboxes support choosing five coherent current originals when older cards remain. Unconfirmed plan, non-working dataset, missing registry, fewer/more/duplicate pieces, stale cards and in-progress refresh cannot enable download. Conflict displays human guidance and refreshes cards/free stock/plans; no stale Blob fallback. Test fixture support remains behind the explicit existing fixture transport.

Validation:

- `uv sync --locked --all-groups` and `pnpm install --frozen-lockfile`: exit0, own dependencies only.
- `uv run pytest tests/sales -q`: **23 PASS** (12 existing, 11 new).
- New tests cover exact canonical bytes, no BOM/partial CSV, exact-five/unique IDs, stale expected_version, mixed plan/registry, cross-dataset, unconfirmed plan, current reserve even with reused key, and public buyer edit coherence.
- One new test uses actual production composition/C2/v4 registry/real one-second job/commit. During export another actual API request reserves the fifth card's piece. First read returns one coherent WAL snapshot; next request rejects STALE_CARD. SQL capture verifies a real BEGIN before first SELECT, exactly one reader connection and **no UPDATE/INSERT/DELETE/COMMIT** in export's read path. No synthetic adapter in that test. This is source production-ASGI evidence, not frozen/native acceptance.
- `pnpm typecheck`: PASS. `vitest run --maxWorkers=1 --fileParallelism=false`: **14 files / 44 PASS** (42 existing + 2 new download/conflict tests).
- Ruff check and `git diff --check`: PASS.
- Canonical schemas regenerated locally with `uv run python scripts/export_openapi.py` then `pnpm contracts:generate`. As initially coordinated, generated files are not included in this domain commit; integrator regenerates after cherry-pick before typecheck/build. Local derived schema files remain available for validation.

Actual final EXE positive/stale/boundaries and preserved historical ZIP remain **not_run pending new freeze + GO**. Earlier59 queue evidence does not certify this adapter. Prepared native controllers are separate commits `1b33405` and `f3d8074`; sales controller must now target the new real export route instead of its prior not_connected observation. Next: deliver commit; update controller; run against integrator-provided final EXE/fingerprints in explicit native window. No provider, public outreach or new UI design.
