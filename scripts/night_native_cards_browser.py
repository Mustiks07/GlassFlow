"""Own a fresh frozen EXE and run the real working-card Playwright regression."""

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

from night_native_additional import ROOT, native, save, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--expected-source-digest", required=True)
    parser.add_argument("--expected-exe-sha256", required=True)
    parser.add_argument("--expected-zip-sha256", required=True)
    parser.add_argument("--port", type=int, default=6901)
    args = parser.parse_args()
    args.exe, args.output = args.exe.resolve(), args.output.resolve()
    assert not args.output.exists(), "Fresh output/data only"
    exe_hash = sha(args.exe.read_bytes())
    archive_hash = sha(args.exe.parent.with_suffix(".zip").read_bytes())
    stamp = json.loads((args.exe.parent / "_internal/glassflow/build-info.json").read_text(encoding="utf-8"))
    assert exe_hash == args.expected_exe_sha256.lower()
    assert archive_hash == args.expected_zip_sha256.lower()
    assert (
        stamp["commit"] == args.expected_commit
        and stamp["source_digest"] == args.expected_source_digest.lower()
    )
    args.output.mkdir(parents=True)
    result = {
        "scope": "automated_native_browser_not_human_not_full_release",
        "status": "not_run",
        "exe_sha256": exe_hash,
        "zip_sha256": archive_hash,
        "commit": stamp["commit"],
        "source_digest": stamp["source_digest"],
    }
    try:
        with native(args, "owned-host", args.port, result):
            state = {
                "scope": "owned_frozen_cards_browser",
                "port": args.port,
                "pid": result["pid"],
                "exe": str(args.exe),
                "fresh_private_data": True,
                "expected_commit": args.expected_commit,
                "expected_source_digest": args.expected_source_digest,
                "expected_exe_sha256": exe_hash,
            }
            state_file = args.output / "owned-host.json"
            save(state_file, state)
            env = dict(os.environ)
            # Specs live under the workspace root while Playwright is installed by the web package.
            module_paths = [str(ROOT / "apps/web/node_modules")]
            if env.get("NODE_PATH"):
                module_paths.append(env["NODE_PATH"])
            env["NODE_PATH"] = os.pathsep.join(module_paths)
            env.update(
                GLASSFLOW_E2E_URL=f"http://127.0.0.1:{args.port}",
                GLASSFLOW_E2E_OWNED_HOST_STATE=str(state_file),
                GLASSFLOW_CARDS_BROWSER_OUTPUT=str(args.output / "playwright"),
            )
            node = shutil.which("node")
            assert node, "Node required only for developer browser automation, not application startup"
            command = [
                node,
                str(ROOT / "apps/web/node_modules/@playwright/test/cli.js"),
                "test",
                "--config",
                str(ROOT / "apps/web/playwright.working-cards-native.config.ts"),
                "--workers=1",
            ]
            with (args.output / "playwright-stdout.txt").open("wb") as log:
                checked = subprocess.run(
                    command,
                    cwd=ROOT / "apps/web",
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    timeout=240,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
            result["playwright_exit_code"] = checked.returncode
            result["status"] = "PASS" if checked.returncode == 0 else "FAIL"
            assert checked.returncode == 0, "Inspect playwright-stdout.txt and Playwright evidence"
    except Exception as exc:
        result.update(status="FAIL", error_type=type(exc).__name__, error=str(exc))
        raise
    finally:
        result["exe_unchanged"] = sha(args.exe.read_bytes()) == exe_hash
        result["zip_unchanged"] = sha(args.exe.parent.with_suffix(".zip").read_bytes()) == archive_hash
        save(args.output / "report.json", result)
        print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
