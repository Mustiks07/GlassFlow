"""Audit actual PyInstaller code-object filenames in the Windows executable and its adjacent stdlib.

This is independent of the ordinary public-content scanner, which also checks non-code content.
"""
import argparse
import json
import marshal
import ntpath
import types
import zipfile
from pathlib import Path

from PyInstaller.archive.readers import CArchiveReader


def inspect_code(code, counts):
    pending = [code]
    while pending:
        item = pending.pop()
        if not isinstance(item, types.CodeType):
            continue
        counts["code_objects"] += 1
        name = item.co_filename
        if ntpath.isabs(name) or ntpath.splitdrive(name)[0] or ".." in name.replace("\\", "/").split("/"):
            counts["nonrelative"] += 1
        pending.extend(c for c in item.co_consts if isinstance(c, types.CodeType))


def check(exe):
    report = {}
    with zipfile.ZipFile(exe.parent / "_internal/base_library.zip") as base:
        counts = {"modules": 0, "code_objects": 0, "nonrelative": 0}
        for member in base.namelist():
            if member.endswith(".pyc"):
                counts["modules"] += 1
                inspect_code(marshal.loads(base.read(member)[16:]), counts)
        report["base_library"] = counts
    bundle = CArchiveReader(str(exe))
    counts = {"modules": 0, "code_objects": 0, "nonrelative": 0}
    for name, entry in bundle.toc.items():
        if entry[-1] == "z":
            archive = bundle.open_embedded_archive(name)
            for module in archive.toc:
                code = archive.extract(module)
                if isinstance(code, types.CodeType):
                    counts["modules"] += 1
                    inspect_code(code, counts)
    report["pyz"] = counts
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    args = parser.parse_args()
    report = check(args.exe)
    print(json.dumps(report, indent=2))
    raise SystemExit(int(any(counts["nonrelative"] or counts["code_objects"] == 0 for counts in report.values())))
