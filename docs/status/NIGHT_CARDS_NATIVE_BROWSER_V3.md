# Real working-card browser E2E — prepared, not executed

Branch/worktree `codex/night-cards-browser`, `GlassFlow-night-cards-browser`, based on integrated adapter `c3ea843`. Production code, root frozen checkout, contracts, final materials and existing tests unchanged.

New `tests/e2e/real/working-cards-native.spec.ts` and `apps/web/playwright.working-cards-native.config.ts` use the repository Playwright runner, one worker, fresh actual browser context and explicitly owned HTTP loopback production base URL. No Windows CUA, fixture/development transport, mocked API, route interception, localStorage injection, hidden DOM changes or security/auth bypass. Normal GET/session and the ordinary local HTTP API are used for setup.

Execution (only after final freeze + parent GO):

1. Parent-owned wrapper checks four independent expected identity values: EXE hash, adjacent ZIP hash, source commit and source_digest. It starts exactly that frozen EXE on own port6901 with a new private data directory and records PID/ownership. The test refuses an absent owned-host state file or a different base URL. Served JS/CSS hashes are compared to the frozen build stamp, not assumed from source code.
2. Real multipart import of all seven unchanged original inputs, verify exact source hashes, create working copy, import real v4 registry (both independently expected hashes pinned), and obtain a genuine quick1s/one-worker validated plan.
3. Fresh browser selects the working dataset through visible start UI. Open “Подтвердить ревизию”: capture closed-support dialog screenshot/AX, assert plan-hex absent from main explanation and accessible content, visibly open “Номер плана для поддержки” and verify real ID/screenshot/AX, close support, then actually confirm the plan through UI. No fabricated plan/commit state.
4. Create five cards via the real API. Visible sales page defaults/selects the current five. Click “Скачать рабочие карточки CSV”; save the actual browser download, compare **exact bytes** to the current canonical API CSV, parse proper quoted CSV (commas/newlines/escaped quotes), assert exact six-column header, five unique remnant rows and three distinct buyer names. Preserve actual request IDs/versions and CSV hash.
5. Reserve one of those previously free non-tempered originals via normal API using actual current version. Keep the real unchanged browser selection/cache; click the same enabled button. Require the UI-sent five IDs/versions to equal the first request, actual HTTP409 STALE_CARD with JSON/no attachment, visible Russian next-action explanation, stale card indicator, disabled download after refetch and **exactly one total download**. No fake success or direct-API-only substitution.

Wrapper `scripts/night_native_cards_browser.py` uses existing native host controller, runs Playwright with direct installed Node CLI, captures stdout/reporter/screenshot/AX/download artifacts under the new private output, then gracefully stops only its own host in finally and verifies exit0/closed port. Runtime failures are recorded FAIL with diagnostics; no fixed-source EXE acceptance is inferred from listing.

Preparation checks: `pnpm install --frozen-lockfile`, `uv sync --locked --all-groups`, wrapper CLI `--help`, Ruff check, `git diff --check` PASS. `pnpm --filter @glassflow/web exec playwright test --config playwright.working-cards-native.config.ts --list`: **1 test / 1 file**, exit0. Initial configuration used ESM-incompatible `__dirname`; replaced with `fileURLToPath(import.meta.url)` and reran list successfully. No application, solver or browser was launched. Actual browser status remains **not_run pending GO**; this does not complete T48 or the earlier blocked native dialog observation.

Prepared command (integrator supplies actual final artifact identities):

```powershell
uv run python scripts/night_native_cards_browser.py --exe FINAL_EXE --output .qa/final-cards-browser-v1 --expected-commit FINAL_COMMIT --expected-source-digest SOURCE_DIGEST --expected-exe-sha256 EXE_SHA256 --expected-zip-sha256 ZIP_SHA256 --port 6901
```

No performance isolation, official closed results, public outreach/provider calls or first-human-user acceptance is claimed.
