"""Extract a new portable archive and verify every declared byte before launch."""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path


def verify(archive: Path, destination: Path):
    if destination.exists():
        raise ValueError("Choose a new extraction directory; existing files are protected")
    root = destination.resolve()
    with zipfile.ZipFile(archive) as source:
        if source.testzip() is not None:
            raise ValueError("Archive CRC failed")
        names = source.namelist()
        if len(set(names)) != len(names):
            raise ValueError("Duplicate archive paths")
        for name in names:
            target = (root / name).resolve()
            if not target.is_relative_to(root) or "\\" in name:
                raise ValueError("Unsafe archive path")
        source.extractall(root)
    packages = list(root.glob("*/package.json"))
    if len(packages) != 1:
        raise ValueError("Expected exactly one portable package")
    directory = packages[0].parent
    manifest = json.loads(packages[0].read_text(encoding="utf-8"))
    expected = manifest["file_hashes_except_manifest"]
    actual = {path.relative_to(directory).as_posix():
              hashlib.sha256(path.read_bytes()).hexdigest()
              for path in directory.rglob("*")
              if path.is_file() and path != packages[0]}
    if actual != expected:
        raise ValueError("Extracted file set or content differs from package manifest")
    return {
        "status": "passed", "archive": str(archive.resolve()),
        "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "directory": str(directory), "verified_files": len(actual),
        "runtime_commit": manifest["runtime_commit"],
        "exe_sha256": actual["GlassFlow.exe"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    result = verify(args.archive, args.destination)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=True))
