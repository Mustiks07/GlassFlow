"""Byte-window scanning must keep Unicode, boundaries and all known signatures."""

import json

import pytest

from glassflow.core import artifact_safety as safety


def credentials():
    return [
        b"AI" + b"za" + b"a" * 35,
        b"sk-" + b"or-v1-" + b"a" * 64,
        b"sk-" + b"pl-" + b"b" * 64,
        b"sk-" + b"proj-" + b"x" * 40,
        b"sk-" + b"svcacct-" + b"y" * 40,
        *(b"gh" + kind + b"_" + b"c" * 40 for kind in (b"p", b"o", b"u", b"s", b"r")),
        b"github_" + b"pat_" + b"e" * 60,
        b"https://api.basisweb.ru/" + b"g/" + b"g" * 32,
        b"http://api.basisweb.ru/" + b"g/" + b"g" * 32,
        b"-----BEGIN " + b"ENCRYPTED PRIVATE KEY-----",
        b"AK" + b"IA" + b"A" * 16,
        b"AS" + b"IA" + b"B" * 16,
        *(b"xox" + kind + b"-" + b"C" * 32 for kind in (b"b", b"a", b"p", b"r", b"s")),
    ]


@pytest.mark.parametrize("codec", ["utf8", "utf-16-le", "utf-16-be"])
@pytest.mark.parametrize("value", credentials(), ids=lambda _: "synthetic-redacted-signature")
def test_all_known_credentials_in_native_bytes_and_chunk_boundaries(codec, value, monkeypatch):
    monkeypatch.setattr(safety, "_SCAN_CHUNK", 128)
    encoded = value.decode("ascii").encode(codec)
    for offset in (0, 1, 127, 128, 129, 255):
        raw = b"\xff" * offset + encoded + b"\xff" * 1024
        assert safety.known_credential(raw)
        findings = safety.artifact_findings("native.pyd", raw)
        assert findings == ["Possible credential in native.pyd; value redacted"]
        assert value.decode() not in " ".join(findings)


@pytest.mark.parametrize("codec", ["utf8", "utf-16-le", "utf-16-be"])
@pytest.mark.parametrize("value", [
    "C:/" + "Users/Иван/worktree/log.json",
    "D:\\" + "Users\\private\\log.json",
    "e:\\\\" + "uSeRs\\\\operator\\log",
    "/home/" + "разработчик/log",
    "/Users/" + "operator/log",
    "ſ:\\" + "Users\\operator\\log",
    "C:/" + "Uſerſ/private/log",
])
def test_unicode_user_paths_json_utf16_and_boundaries(codec, value, monkeypatch):
    monkeypatch.setattr(safety, "_SCAN_CHUNK", 128)
    for text in (value, json.dumps({"path": value}, ensure_ascii=False)):
        assert safety.LOCAL_USER_PATH.search(text)
        encoded = text.encode(codec)
        for offset in (0, 1, 127, 128, 129):
            assert safety.local_user_path(b"\xff" * offset + encoded + b"\xff" * 128)


@pytest.mark.parametrize("codec", ["utf8", "utf-16-le", "utf-16-be"])
def test_arbitrary_length_separators_and_no_whole_file_decode(codec, monkeypatch):
    monkeypatch.setattr(safety, "_SCAN_CHUNK", 128)
    path = "C:" + "\\" * 10000 + "Users" + "\\" * 10000 + "private/log"
    assert safety.local_user_path(path.encode(codec))
    assert max(len(prefix) for prefix, _, _ in safety._SIGNATURES) <= safety._SIGNATURE_OVERLAP


@pytest.mark.parametrize("text", [
    "C:/" + "Users/ ", "C:/" + "Users/\u2003", "C:/" + "Users/<private>",
    "/home/", "/Users//invalid", "C:/User/private", "relative/Users", "xUsers\\private",
])
def test_non_paths_keep_legacy_text_semantics(text):
    assert safety.local_user_path(text.encode()) == bool(safety.LOCAL_USER_PATH.search(text))


@pytest.mark.parametrize("codec", ["utf8", "utf-16-le", "utf-16-be"])
def test_native_symbol_boundary_remains_safe_and_real_authorization_detected(codec):
    harmless = "_Z17highs_" + "Callback" * 6 + "__cxx1112basic_string"
    assert not safety.known_credential(harmless.encode(codec))
    token = "gh" + "s_" + "a" * 36
    assert not safety.known_credential(("prefix_" + token).encode(codec))
    assert safety.known_credential(("Authorization: Bearer " + token).encode(codec))
