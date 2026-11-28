"""Scan a concrete shipping tree with the same strict guards as uploaded reports."""

import argparse

from glassflow.core.artifact_safety import (  # noqa: F401
    CERTIFI_CA_SHA256,
    PATTERNS,
    artifact_findings,
    safe_artifact_name,
)


def scan(root):
    errors = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            errors.append(f"Forbidden symbolic link: {safe_artifact_name(relative)}")
        elif path.is_file():
            errors.extend(artifact_findings(relative, path.read_bytes()))
    return errors


if __name__ == "__main__":
    from pathlib import Path

    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    if not args.directory.is_dir():
        raise SystemExit("Package directory missing")
    findings = scan(args.directory)
    if findings:
        raise SystemExit("\n".join(findings))
    print("PASS: scanned concrete package for known credentials, private state and local user paths")
