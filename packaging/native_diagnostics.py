"""Normalize approved upstream compiler diagnostics in staged, unsigned PE copies.

The catalog pins both input and output. No executable bytes, import names or pointer fields may
change. This helper is build-only. A release must still pass its independent scanner and native tests.
"""
import array
import bisect
import collections
import hashlib
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

import pefile
from frozen_inputs import SPLITROOT_DOC_DIGEST, public_splitroot_doc

HOME = re.compile(rb"(?i)(?:[a-z]:[\\/]+Users[\\/]+|/(?:home|Users)/)[A-Za-z0-9_.-]+")
SOURCE = re.compile(rb"[-A-Za-z0-9_.:~+()@{}% /\\]+?\.(?:cpp|hpp|pxd|pyx|inc|cc|rs|h|c)(?![A-Za-z0-9_])")
SOURCE_ROOTS = (b"/cpython", b"/python-", b"/python/", b"/scipy", b"/numpy", b"/sklearn", b"/scikit-learn",
                b"/.cargo/", b"/cargo/", b"/registry/src/", b"/ortools", b"/or-tools", b"/vcpkg/",
                b"/cython/", b"/meson_", b"/.pixi/", b"/.uv/", b"/build/", b"/openssl-")
EXECUTABLE = 0x20000000


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def pointers(pe, data):
    """File offsets of loader relocation slots and their mapped target addresses."""
    slots, targets = [], collections.defaultdict(list)
    for block in getattr(pe, "DIRECTORY_ENTRY_BASERELOC", ()):
        for relocation in block.entries:
            if relocation.type == 0:  # PE block padding.
                continue
            if relocation.type != 10:
                raise ValueError("Unrecognized relocation in x64 native diagnostic input")
            off = pe.get_offset_from_rva(relocation.rva)
            slots.append(off)
            target = struct.unpack_from("<Q", data, off)[0] - pe.OPTIONAL_HEADER.ImageBase
            if 0 <= target < pe.OPTIONAL_HEADER.SizeOfImage:
                try:
                    targets[pe.get_offset_from_rva(target)].append(off)
                except pefile.PEFormatError:
                    continue  # Virtual-only target, outside the stored PE bytes.
    return sorted(slots), targets


def pe_checksum(payload, field_offset):
    """PE checksum (little-endian 16-bit sum plus file length), ignoring its own four bytes."""
    raw = bytearray(payload)
    struct.pack_into("<I", raw, field_offset, 0)
    if len(raw) % 2:
        raw.append(0)
    words = array.array("H")
    words.frombytes(raw)
    if sys.byteorder != "little":
        words.byteswap()
    total = sum(words)
    while total >> 16:
        total = (total & 0xffff) + (total >> 16)
    return (total + len(payload)) & 0xffffffff


def rewrite_diagnostics(data, name, doc):
    pe = pefile.PE(data=data, fast_load=True)
    try:
        return _rewrite(pe, data, name, doc)
    finally:
        pe.close()


def _rewrite(pe, data, name, doc):
    if pe.FILE_HEADER.Machine != 0x8664 or pe.OPTIONAL_HEADER.Magic != 0x20B:
        raise ValueError("Only approved AMD64 PE images are supported")
    security = pe.OPTIONAL_HEADER.DATA_DIRECTORY[4]
    if security.VirtualAddress or security.Size:
        raise ValueError("Refusing to change a PE with embedded signing information")
    pe.parse_data_directories(directories=[5, 6])
    slots, targets = pointers(pe, data)
    addresses = sorted(targets)
    directories = [(pe.get_offset_from_rva(d.VirtualAddress), d.Size) for i, d in
                   enumerate(pe.OPTIONAL_HEADER.DATA_DIRECTORY) if i != 4 and d.VirtualAddress and d.Size]
    debug = {e.struct.PointerToRawData + 24: e.struct.PointerToRawData + e.struct.SizeOfData
             for e in getattr(pe, "DIRECTORY_ENTRY_DEBUG", ()) if e.struct.Type == 2 and
             data[e.struct.PointerToRawData:e.struct.PointerToRawData + 4] == b"RSDS"}
    out = bytearray(data)
    counts = collections.Counter()
    spans = []

    def change(start, old, new, classification, source_length):
        end = start + len(old)
        section = pe.get_section_by_offset(start)
        if section is None or section.Characteristics & EXECUTABLE or section.Name.rstrip(b"\x00") not in {b".rdata", b".data"}:
            raise ValueError("A proposed diagnostic field lies outside a permitted data section")
        if classification != "stdlib_documentation" and section.Name.rstrip(b"\x00") != b".rdata":
            raise ValueError("Native compiler filename is outside read-only data")
        if start + source_length > section.PointerToRawData + section.SizeOfRawData:
            raise ValueError("Diagnostic string crosses the section boundary")
        if any(a < end and start < a + n for a, n in directories):
            raise ValueError("Proposed edit intersects a PE directory")
        slot_index = bisect.bisect_right(slots, start - 8)
        if slot_index < len(slots) and slots[slot_index] < end:
            raise ValueError("Proposed edit intersects a relocation slot")
        address_index = bisect.bisect_right(addresses, start)
        if address_index < len(addresses) and addresses[address_index] < end:
            raise ValueError("A relocation references the interior of the proposed edit")
        if old != data[start:end] or len(old) != len(new) or b"\x00" in new:
            raise ValueError("Diagnostic edit is not an equal-length text replacement")
        if any(a < end and start < b for a, b in spans):
            raise ValueError("Diagnostic edits overlap")
        out[start:end] = new
        spans.append((start, end))
        counts[classification] += 1

    docbytes = doc.encode()
    public = public_splitroot_doc(doc).encode()
    if sha(docbytes) != SPLITROOT_DOC_DIGEST or public == docbytes:
        raise ValueError("Unexpected CPython documentation reference")
    docspans = []
    if name == "python312.dll":
        pos = data.find(docbytes)
        while pos != -1:
            change(pos, docbytes, public, "stdlib_documentation", len(docbytes))
            docspans.append((pos, pos + len(docbytes)))
            pos = data.find(docbytes, pos + len(docbytes))
    for hit in HOME.finditer(data):
        pos = hit.start()
        if any(a <= pos < b for a, b in docspans):
            continue
        if pos in debug:
            length = debug[pos] - pos
            full = data[pos:pos + length].rstrip(b"\x00")
            if not full.lower().endswith(b".pdb") or b"\x00" in full or len(full) >= length or not full.isascii():
                raise ValueError("Unexpected RSDS filename")
            category = "codeview_pdb"
        else:
            source = SOURCE.match(data, pos)
            if source is None:
                raise ValueError(f"Unclassified native path in {name} at offset {pos}")
            full = source.group()
            length = len(full)
            after = pos + length
            normalized = full.lower().replace(b"\\", b"/")
            sklearn_generated = (name == "sklearn/_cyutility.cp312-win_amd64.pyd"
                                 and b"/temp/" in normalized and normalized.endswith(b"/_cyutility.pyx"))
            if not full.isascii() or not (sklearn_generated or any(root in normalized for root in SOURCE_ROOTS)):
                raise ValueError(f"Unrecognized source tree in {name} at offset {pos}")
            if full.lower().endswith(b".rs") and any(
                    struct.unpack_from("<Q", data, off + 8)[0] == length for off in targets.get(pos, ())):
                category = "rust_source_slice"
            else:
                if data[after:after + 1] != b"\x00":
                    raise ValueError(f"Source filename lacks a terminator or typed slice in {name} at offset {pos}")
                # The compiler may align a string immediately after a binary constant or prefix a
                # DOS source name with a literal backslash. Check its start, not just a suffix match.
                prefix = pos - 1 if data[pos - 1:pos] == b"\\" else pos
                previous = data[prefix - 1]
                if not (previous < 32 or previous > 126 or prefix in targets or pos in targets or
                        pe.get_rva_from_offset(prefix) % 16 == 0):
                    raise ValueError(f"Unverified source string boundary in {name} at offset {pos}")
                category = "c_source_string"
        root = hit.group()
        change(pos, root, b"src" + b"_" * (len(root) - 3), category, length)
    if not counts or HOME.search(out):
        raise ValueError(f"Unresolved or absent compiler diagnostics in {name}")
    # Assert the complete section layout and every executable section's original bytes.
    for section in pe.sections:
        if section.Characteristics & EXECUTABLE:
            start, size = section.PointerToRawData, section.SizeOfRawData
            if data[start:start + size] != out[start:start + size]:
                raise ValueError("Executable section changed")
    if pe.OPTIONAL_HEADER.CheckSum:
        field = pe.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum")
        struct.pack_into("<I", out, field, pe_checksum(out, field))
    if len(out) != len(data):
        raise ValueError("PE layout changed")
    return bytes(out), dict(sorted(counts.items()))


def require_unsigned(sources):
    """Check both embedded signatures and Windows catalog signing before producing derivatives."""
    if not sources:
        return
    program = (
        "$ErrorActionPreference='Stop'; [Console]::InputEncoding=[Text.UTF8Encoding]::new($false); "
        "Import-Module (Join-Path $PSHOME 'Modules/Microsoft.PowerShell.Security/Microsoft.PowerShell.Security.psd1'); "
        "$paths=ConvertFrom-Json ([Console]::In.ReadToEnd()); "
        "foreach($p in $paths){(Get-AuthenticodeSignature -LiteralPath $p).Status.ToString()}"
    )
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", program],
        input=json.dumps(sources), text=True, encoding="utf8", capture_output=True, timeout=120)
    if result.returncode != 0 or result.stdout.splitlines() != ["NotSigned"] * len(sources):
        raise ValueError("Windows did not confirm all native diagnostic inputs are unsigned")


def public_binaries(toc, workdir, catalog, doc):
    """Only exact source and result digests from catalog receive a staged derivative."""
    result, report = [], {}
    require_unsigned([str(src) for dest, src, _ in toc if Path(dest).as_posix() in catalog])
    for dest, src, kind in toc:
        name = Path(dest).as_posix()
        if name in catalog:
            raw = Path(src).read_bytes()
            approved = catalog[name]
            if len(raw) != approved["size_bytes"] or sha(raw) != approved["input_sha256"]:
                raise ValueError(f"Unreviewed native input for {name}")
            public, fields = rewrite_diagnostics(raw, name, doc)
            if sha(public) != approved["output_sha256"] or fields != approved["fields"]:
                raise ValueError(f"Unreviewed diagnostic result for {name}")
            staged = workdir / "native" / name
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(public)
            src = str(staged)
            report[name] = approved
        result.append((dest, src, kind))
    workdir.mkdir(parents=True, exist_ok=True)
    (workdir / "native-diagnostics.json").write_text(json.dumps(report, indent=2) + "\n", "utf8")
    return result
