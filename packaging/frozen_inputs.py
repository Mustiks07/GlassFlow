"""Prepare public frozen inputs without changing source artifacts."""
import hashlib
import json
import marshal
import types
import zipfile
from pathlib import Path

# Exact CPython 3.12.11 ntpath.splitroot help text, verified on the pinned interpreter.
SPLITROOT_DOC_DIGEST = "22b6547d11d1b53f8279a182153db0d4c2ec210e6c340d1621eeea58bfb5edd6"


def migration_files(root):
    result = []
    for folder in ("core", "modules/cutting", "modules/intelligence"):
        tree = root / "backend" / "glassflow" / folder / "migrations"
        for path in sorted(tree.rglob("*.py")):
            if "__pycache__" not in path.parts:
                result.append((str(path), path.parent.relative_to(root / "backend").as_posix()))
    sql = root / "backend/glassflow/modules/cutting/migrations/0001_cutting.sql"
    result.append((str(sql), sql.parent.relative_to(root / "backend").as_posix()))
    return result


def public_splitroot_doc(doc):
    if hashlib.sha256(doc.encode("utf8")).hexdigest() != SPLITROOT_DOC_DIGEST:
        return doc
    # Replace both argument and expected tail in one illustrative example, at equal length.
    return doc.replace("Users/Barney", "Media/Sample")


def clean_ntpath(code):
    constants = []
    for index, value in enumerate(code.co_consts):
        if isinstance(value, types.CodeType):
            value = clean_ntpath(value)
        elif index == 0 and code.co_name == "splitroot" and isinstance(value, str):
            value = public_splitroot_doc(value)
        constants.append(value)
    if all(left is right for left, right in zip(constants, code.co_consts, strict=True)):
        return code
    return code.replace(co_consts=tuple(constants))


def public_data(toc, workdir):
    """Filter wheel build recipes and normalize one documentation example in the stdlib archive."""
    workdir.mkdir(parents=True, exist_ok=True)
    result = []
    report = {}
    for dest, source, kind in toc:
        member = Path(dest)
        if (member.name == "DELVEWHEEL" and member.parent.name.endswith(".dist-info")
                and member.parent.name.startswith(("numpy-", "scipy-"))):
            report[member.as_posix()] = {"action": "exclude_build_recipe",
                                         "input_sha256": hashlib.sha256(Path(source).read_bytes()).hexdigest()}
            continue  # Build tool command line only. Licenses and import metadata stay available.
        if member.as_posix() == "base_library.zip":
            public_zip = workdir / "base_library.zip"
            with zipfile.ZipFile(source) as original, zipfile.ZipFile(public_zip, "w") as target:
                for item in original.infolist():
                    payload = original.read(item)
                    if item.filename == "ntpath.pyc":
                        payload = payload[:16] + marshal.dumps(clean_ntpath(marshal.loads(payload[16:])))
                    target.writestr(item, payload)
            report[member.as_posix()] = {"action": "normalize_exact_public_example",
                "input_sha256": hashlib.sha256(Path(source).read_bytes()).hexdigest(),
                "output_sha256": hashlib.sha256(public_zip.read_bytes()).hexdigest()}
            source = str(public_zip)
        result.append((dest, source, kind))
    (workdir / "public-metadata.json").write_text(json.dumps(report, indent=2) + "\n", "utf8")
    return result
