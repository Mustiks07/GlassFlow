"""Regressions for the Windows frozen distribution's build-time input preparation."""
import ctypes
import hashlib
import json
import marshal
import ntpath
import struct
import sys
import zipfile
from pathlib import Path

import pytest

HELPERS = Path(__file__).resolve().parents[2] / "packaging"


@pytest.fixture
def helpers(monkeypatch):
    monkeypatch.syspath_prepend(str(HELPERS))
    import frozen_inputs

    return frozen_inputs


def test_migrations_preserve_sql_and_exclude_caches(tmp_path, helpers):
    tree = tmp_path / "backend/glassflow/modules/cutting/migrations"
    (tree / "__pycache__").mkdir(parents=True)
    for name in ("env.py", "0001_cutting.sql", "unrelated.sql", "__pycache__/env.pyc", "__pycache__/stray.py"):
        (tree / name).touch()
    items = helpers.migration_files(tmp_path)
    assert {(Path(path).name, dest) for path, dest in items} == {
        ("env.py", "glassflow/modules/cutting/migrations"),
        ("0001_cutting.sql", "glassflow/modules/cutting/migrations"),
    }


def test_exact_docstring_and_zip_keep_code_filename_and_unrelated_members(tmp_path, helpers):
    if not hasattr(ntpath, "splitroot") or hashlib.sha256(ntpath.splitroot.__doc__.encode()).hexdigest() != helpers.SPLITROOT_DOC_DIGEST:
        pytest.skip("exact pinned CPython documentation is required")
    doc = ntpath.splitroot.__doc__
    assert helpers.public_splitroot_doc(doc + "X") == doc + "X"
    code = compile("def splitroot():\n    " + repr(doc) + "\n    return 19\n", "ntpath.py", "exec")
    payload = bytes(16) + marshal.dumps(code)
    source = tmp_path / "original.zip"
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr("ntpath.pyc", payload)
        archive.writestr("untouched.pyc", payload)
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    toc = [
        ("base_library.zip", str(source), "DATA"), ("numpy-2.dist-info/DELVEWHEEL", str(source), "DATA"),
        ("numpy-2.dist-info/METADATA", str(source), "DATA"), ("other.dist-info/DELVEWHEEL", str(source), "DATA"),
    ]
    new = helpers.public_data(toc, tmp_path / "staging")
    assert [item[0] for item in new] == ["base_library.zip", "numpy-2.dist-info/METADATA", "other.dist-info/DELVEWHEEL"]
    assert hashlib.sha256(source.read_bytes()).hexdigest() == source_hash
    with zipfile.ZipFile(new[0][1]) as archive:
        updated = marshal.loads(archive.read("ntpath.pyc")[16:])
        assert archive.read("untouched.pyc") == payload
        namespace = {}
        exec(updated, namespace)
        fn = namespace["splitroot"]
        assert fn() == 19 and fn.__doc__ == helpers.public_splitroot_doc(doc) != doc
        assert len(fn.__doc__) == len(doc)
        assert fn.__code__.co_filename == updated.co_filename == "ntpath.py"


@pytest.fixture
def native(helpers):
    if sys.platform != "win32":
        pytest.skip("pinned Windows native input")
    import native_diagnostics
    catalog = json.loads((HELPERS / "native-diagnostic-catalog.json").read_text(encoding="utf8"))["files"]
    source = Path(sys.base_prefix) / "DLLs/_asyncio.pyd"
    if not source.is_file() or native_diagnostics.sha(source.read_bytes()) != catalog["_asyncio.pyd"]["input_sha256"]:
        pytest.skip("native checks use the pinned Windows interpreter's _asyncio input")
    return native_diagnostics, source, catalog


def test_staged_unsigned_pe_has_same_size_code_and_windows_checksum(tmp_path, native):
    import pefile

    nd, source, catalog = native
    original = source.read_bytes()
    result = nd.public_binaries([("_asyncio.pyd", str(source), "EXTENSION")], tmp_path, catalog, ntpath.splitroot.__doc__)
    staged = Path(result[0][1])
    out = staged.read_bytes()
    assert out != original and len(out) == len(original) and source.read_bytes() == original
    assert nd.sha(out) == catalog["_asyncio.pyd"]["output_sha256"]
    assert not nd.HOME.search(out)
    with pefile.PE(data=original, fast_load=True) as pe:
        for section in pe.sections:
            if section.Characteristics & nd.EXECUTABLE:
                start = section.PointerToRawData
                end = start + section.SizeOfRawData
                assert out[start:end] == original[start:end]
        field = pe.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum")
        expected = ctypes.c_ulong()
        stored = ctypes.c_ulong()
        assert ctypes.windll.imagehlp.MapFileAndCheckSumW(str(staged), ctypes.byref(stored), ctypes.byref(expected)) == 0
        assert nd.pe_checksum(out, field) == expected.value
        if pe.OPTIONAL_HEADER.CheckSum:
            assert stored.value == expected.value


def test_unknown_or_signed_or_executable_input_fails_closed(tmp_path, native):
    import pefile

    nd, source, catalog = native
    raw = source.read_bytes()
    with pefile.PE(data=raw, fast_load=True) as pe:
        cert = pe.OPTIONAL_HEADER.DATA_DIRECTORY[4].get_file_offset()
        section = pe.get_section_by_offset(nd.HOME.search(raw).start())
        characteristic = section.get_field_absolute_offset("Characteristics")
        for position, value, expected in [
            (cert, 128, "signing information"),
            (characteristic, section.Characteristics | nd.EXECUTABLE, "permitted data section"),
        ]:
            changed = bytearray(raw)
            struct.pack_into("<I", changed, position, value)
            with pytest.raises(ValueError, match=expected):
                nd.rewrite_diagnostics(bytes(changed), "_asyncio.pyd", ntpath.splitroot.__doc__)
    bad = dict(catalog["_asyncio.pyd"], output_sha256="0" * 64)
    with pytest.raises(ValueError, match="Unreviewed diagnostic result"):
        nd.public_binaries([("_asyncio.pyd", str(source), "EXTENSION")], tmp_path, {"_asyncio.pyd": bad}, ntpath.splitroot.__doc__)
    assert not (tmp_path / "native/_asyncio.pyd").exists()

def test_source_and_signing_status_are_required_before_creating_a_derivative(tmp_path, native, monkeypatch):
    import subprocess

    nd, source, catalog = native
    wrong_hash = dict(catalog["_asyncio.pyd"], input_sha256="0" * 64)
    with pytest.raises(ValueError, match="Unreviewed native input"):
        nd.public_binaries([("_asyncio.pyd", str(source), "EXTENSION")], tmp_path,
                           {"_asyncio.pyd": wrong_hash}, ntpath.splitroot.__doc__)
    monkeypatch.setattr(nd.subprocess, "run", lambda *args, **kw: subprocess.CompletedProcess([], 0, "Valid\n", ""))
    with pytest.raises(ValueError, match="did not confirm"):
        nd.public_binaries([("_asyncio.pyd", str(source), "EXTENSION")], tmp_path, catalog, ntpath.splitroot.__doc__)
    assert not (tmp_path / "native").exists()


def test_relative_filename_audit_checks_nested_functions(helpers):
    pytest.importorskip("PyInstaller")
    from check_code_filenames import inspect_code

    code = compile("def f(): return 1", "module.py", "exec")
    nested = code.co_consts[0].replace(co_filename="../source/hidden.py")
    counts = {"code_objects": 0, "nonrelative": 0}
    inspect_code(code.replace(co_consts=(nested, None)), counts)
    assert counts == {"code_objects": 2, "nonrelative": 1}
