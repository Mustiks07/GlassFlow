"""Shared shipping guards. Findings identify the file, never the matched value."""

import hashlib
import io
import re
import stat
import zipfile
from itertools import chain
from pathlib import PurePosixPath

from pypdf import PdfReader
from pypdf.errors import PyPdfError

PATTERNS = [
    re.compile(rb"AIza[0-9A-Za-z_-]{35}"),
    re.compile(rb"sk-or-v1-[0-9a-fA-F]{64}"),
    re.compile(rb"sk-pl-[0-9a-fA-F]{64}"),
    re.compile(rb"(?<![A-Za-z0-9_])sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{32,}"),
    re.compile(rb"(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(rb"(?<![A-Za-z0-9_])github_pat_[A-Za-z0-9_]{40,}"),
    re.compile(rb"https?://api\.basisweb\.ru/g/[A-Za-z0-9_-]{24,}"),
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----"),
    re.compile(rb"(?<![A-Z0-9])(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Z0-9])"),
    re.compile(rb"xox[baprs]-[0-9A-Za-z-]{24,}"),
]

# Public Mozilla CA pinned by uv.lock. No arbitrary PEM exception is allowed.
CERTIFI_CA_SHA256 = "bb92c6ac31c92f4f553bffd6bf093db02c858c23e111b0b4df9bafa3fdbe00d1"

LOCAL_USER_PATH = re.compile(
    r"(?i)(?:[a-z]:[\\/]+Users[\\/]+[^\\/\s\"'<>|]+|"
    r"/(?:home|Users)/[^/\s\"'<>|]+)"
)

# Search literal signatures in bounded byte windows before invoking regexes.
# Every credential expression above has one of these prefixes and accepts a
# complete match within 1024 following bytes. A preceding code unit preserves
# the token-boundary checks; no binary file/type is exempt from inspection.
_KEY_PREFIXES = (
    b"AIza", b"sk-", b"ghp_", b"gho_", b"ghu_", b"ghs_", b"ghr_",
    b"github_pat_", b"http://api.basisweb.ru/g/", b"https://api.basisweb.ru/g/",
    b"-----BEGIN ", b"AKIA", b"ASIA", b"xoxb-", b"xoxa-", b"xoxp-", b"xoxr-", b"xoxs-",
)
_ENCODINGS = (("utf8", 1), ("utf-16-le", 2), ("utf-16-be", 2))
_SIGNATURES = tuple((prefix.decode("ascii").encode(codec), codec, unit)
                    for codec, unit in _ENCODINGS for prefix in _KEY_PREFIXES)
_PATH_WORDS = tuple((word.encode(codec), codec, unit, "home" if word == "home" else "users")
                   for codec, unit in _ENCODINGS
                   for word in ("users", "uſers", "userſ", "uſerſ", "home"))
_SCAN_CHUNK = 1_048_576
_SIGNATURE_OVERLAP = 64


def known_credential(content):
    """Inspect every byte without decoding whole native binaries as UTF-16."""
    for offset in range(0, len(content), _SCAN_CHUNK):
        chunk = content[offset:offset + _SCAN_CHUNK + _SIGNATURE_OVERLAP]
        for prefix, codec, unit in _SIGNATURES:
            start = chunk.find(prefix)
            while start >= 0:
                position = offset + start
                beginning = position - unit if position >= unit else position
                window = content[beginning:position + 1024]
                if unit == 2:
                    # Relative to the signature, not file offset: UTF-16 strings
                    # embedded at odd binary offsets are checked as well.
                    window = window.decode(codec, errors="replace").encode("utf8")
                if any(pattern.search(window) for pattern in PATTERNS):
                    return True
                start = chunk.find(prefix, start + 1)
    return False


def _username_start(content, position, codec, *, linux=False):
    value = content[position:position + 4].decode(codec, errors="replace")
    return bool(value) and not value[0].isspace() and value[0] not in ("/\"'<>|" if linux else "\\/\"'<>|")


def _path_word(content, position, end, codec, unit, word):
    slash = "/".encode(codec)
    separators = (slash, "\\".encode(codec))
    # POSIX homes have exactly '/' before and after the word. The username
    # is checked as Unicode, so non-ASCII names and whitespace retain semantics.
    if (content[max(0, position - unit):position] == slash
            and content[end:end + unit] == slash
            and _username_start(content, end + unit, codec, linux=True)):
        return True
    if word != "users":
        return False
    before = position
    while before >= unit and content[before - unit:before] in separators:
        before -= unit
    if before == position or before < 2 * unit:
        return False
    drive_end = before - unit
    drive_start = max(0, drive_end - 4)
    drive_start += (drive_end - drive_start) % unit
    drive = content[drive_start:drive_end].decode(codec, errors="replace")[-1:]
    if content[before - unit:before] != ":".encode(codec) or not re.fullmatch(r"[a-z]", drive, re.I):
        return False
    after = end
    while content[after:after + unit] in separators:
        after += unit
    return after > end and _username_start(content, after, codec)


def local_user_path(content):
    """Find UTF-8/UTF-16 homes with bounded temporary buffers and no path echo."""
    for offset in range(0, len(content), _SCAN_CHUNK):
        chunk = content[offset:offset + _SCAN_CHUNK + _SIGNATURE_OVERLAP].lower()
        for prefix, codec, unit, word in _PATH_WORDS:
            start = chunk.find(prefix)
            while start >= 0:
                position = offset + start
                if _path_word(content, position, position + len(prefix), codec, unit, word):
                    return True
                start = chunk.find(prefix, start + 1)
    return False


def normalized_public_text(text):
    """Make a separate public copy; raw evidence must never be overwritten."""
    return LOCAL_USER_PATH.sub("<LOCAL_USER_HOME>", text)


def safe_artifact_name(name):
    label = normalized_public_text(name)
    for pattern in PATTERNS:
        label = pattern.sub(b"<REDACTED>", label.encode("utf8")).decode("utf8")
    return label.replace("\n", "\\n").replace("\r", "\\r")


def artifact_findings(name, content, *, _depth=0):
    """Inspect one relative POSIX member, usable by directory and ZIP guards."""
    errors = []
    path = PurePosixPath(name)
    label = safe_artifact_name(name)
    lowered = path.name.lower()
    approved_ca = (
        name.endswith("_internal/certifi/cacert.pem")
        and hashlib.sha256(content).hexdigest() == CERTIFI_CA_SHA256
    )
    private_name = (
        re.search(r"_KEY\.(?:csv|json)$", path.name, re.I)
        or lowered == ".env"
        or (lowered.startswith(".env.") and lowered != ".env.example")
        or lowered in {"glassflow.db", "pending-restore.json", "settings.json", "credentials.json",
                       "token.json", "tokens.json", "cookies.json", "storage-state.json"}
        or any(part.lower() in {".git", ".venv", "__pycache__", ".qa", "backups"} for part in path.parts)
        or lowered.endswith((".db-wal", ".db-shm", ".sqlite-wal", ".sqlite-shm"))
    )
    if private_name:
        errors.append(f"Forbidden runtime file: {label}")
    if path.suffix.lower() in {".db", ".sqlite", ".sqlite3", ".joblib", ".pkl", ".pem", ".key"} and not approved_ca:
        errors.append(f"Unapproved runtime artifact: {label}")
    credential = known_credential(content)
    user_path = bool(LOCAL_USER_PATH.search(name)) or local_user_path(content)
    if credential:
        errors.append(f"Possible credential in {label}; value redacted")
    if path.suffix.lower() == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(content))
            texts = (page.extract_text() or "" for page in reader.pages)
            for text in chain(texts, (str(reader.metadata or {}),)):
                encoded = text.encode("utf8")
                user_path = user_path or local_user_path(encoded)
                credential = credential or known_credential(encoded)
        except (PyPdfError, ValueError, TypeError, KeyError):
            errors.append(f"Unreadable PDF artifact: {label}")
    if user_path:
        errors.append(f"Local user path in {label}; value redacted")
    if credential:
        if not any(error.startswith("Possible credential") for error in errors):
            errors.append(f"Possible credential in {label}; value redacted")
    if path.suffix.lower() == ".zip":
        try:
            if len(content) > 64_000_000 or _depth >= 2:
                raise ValueError("archive limits")
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                members = archive.infolist()
                names = [member.filename for member in members]
                if (len(members) > 10000 or sum(member.file_size for member in members) > 200_000_000
                        or any(stat.S_ISLNK(member.external_attr >> 16) for member in members)
                        or len({member.casefold() for member in names}) != len(names)
                        or any(PurePosixPath(member).is_absolute() or ".." in PurePosixPath(member).parts
                               or "\\" in member or ":" in member for member in names)):
                    raise ValueError("archive limits or paths")
                for member in members:
                    if not member.is_dir():
                        errors.extend(artifact_findings(f"{name}!/{member.filename}", archive.read(member),
                                                        _depth=_depth + 1))
        except (zipfile.BadZipFile, RuntimeError, OSError, ValueError, NotImplementedError):
            errors.append(f"Unsafe or unreadable ZIP artifact: {label}")
    return errors
