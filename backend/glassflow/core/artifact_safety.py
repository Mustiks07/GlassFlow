"""Shared shipping guards. Findings identify the file, never the matched value."""

import hashlib
import io
import re
import stat
import zipfile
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
    if any(pattern.search(content) for pattern in PATTERNS):
        errors.append(f"Possible credential in {label}; value redacted")
    # JSON may contain doubled backslashes; native Windows files may be UTF-16.
    texts = [content.decode("utf8", errors="replace")]
    if b"\x00" in content:
        texts.extend(content.decode(codec, errors="replace") for codec in ("utf-16-le", "utf-16-be"))
    if path.suffix.lower() == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(content))
            texts.extend(page.extract_text() or "" for page in reader.pages)
            texts.append(str(reader.metadata or {}))
        except (PyPdfError, ValueError, TypeError, KeyError):
            errors.append(f"Unreadable PDF artifact: {label}")
    if LOCAL_USER_PATH.search(name) or any(LOCAL_USER_PATH.search(text) for text in texts):
        errors.append(f"Local user path in {label}; value redacted")
    if any(pattern.search(text.encode("utf8")) for pattern in PATTERNS for text in texts[1:]):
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
