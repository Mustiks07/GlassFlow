# Narrow employee UI text correction

Branch `codex/night-ux-text-polish`, based on integrator `4308153`. Parent authorized these three frontend corrections after the read-only source audit; no runtime/backend/contracts/physical identifiers changed.

- Workflow queue maps the three known reminder fallback summaries (`interest`, `quote_example`, `specific_remnant`) to Russian task names. Only reminder rows use this mapping. Authored task text and next-action links remain intact; other queue rows and physical labels such as R006 remain unchanged.
- Cutting plan confirmation explains the selected revision and reservation effect without displaying the service `plan-<hex>` in its main paragraph. The exact plan number remains available under a closed “Номер плана для поддержки” section inside the confirmation. Coverage and affected-piece counts remain visible; mutation payloads and server guards unchanged.
- Field-error translation passes the selected server message through the existing `humanText` helper. Known raw `message: unknown` now displays “Проверьте значение”; meaningful Russian messages and existing reason-code translations remain available. The error response and diagnostics are retained.

Validation: `pnpm typecheck` / `tsc -b` exit 0. Existing frontend suite `pnpm --filter @glassflow/web exec vitest run --maxWorkers=1 --fileParallelism=false`: **13 files, 42 tests PASS**, exit 0, 39.73 s. `git diff --check` PASS. No new test-only implementation mirrors, browser/native runs, solver, frozen build or schema generation. These checks establish source compatibility and existing frontend regressions, not final-EXE or new-user acceptance.

Next: integrator cherry-picks this narrow commit, rebuilds the final EXE, and performs the coordinated browser/native verification of empty-text reminder queue, plan confirmation and the unknown-material error path. Physical inventory labels and source data remain unchanged. Own worktree only; no process/server remains from this task.
