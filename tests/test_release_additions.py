import importlib.util
from pathlib import Path


def test_included_quota_credential_is_rejected_in_actual_release_files(tmp_path):
    path = Path(__file__).resolve().parents[1] / "scripts" / "scan_release.py"
    spec = importlib.util.spec_from_file_location("release_scan_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    artifact = tmp_path / "client.js"
    artifact.write_bytes(b"sk-" + b"pl-" + b"a" * 64)
    errors = module.scan(tmp_path)
    assert errors == ["Possible credential in client.js; value redacted"]
    assert "a" * 64 not in " ".join(errors)


def test_release_scan_rejects_account_tokens_and_private_group_links_without_echo(tmp_path):
    path = Path(__file__).resolve().parents[1] / "scripts" / "scan_release.py"
    spec = importlib.util.spec_from_file_location("release_account_scan_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    values = [b"gh" + b"p_" + b"a" * 36, b"github_" + b"pat_" + b"b" * 80,
              b"https://api.basisweb.ru/" + b"g/" + b"c" * 44]
    artifact = tmp_path / "client.js"
    for value in values:
        artifact.write_bytes(value)
        errors = module.scan(tmp_path)
        assert errors == ["Possible credential in client.js; value redacted"]
        assert value.decode() not in " ".join(errors)


def test_account_prefix_inside_native_highs_symbol_is_not_a_credential(tmp_path):
    path = Path(__file__).resolve().parents[1] / "scripts" / "scan_release.py"
    spec = importlib.util.spec_from_file_location("release_native_symbol_scan", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    artifact = tmp_path / "vendor.pyd"
    artifact.write_bytes(b"_Z17highs_" + b"Callback" * 6 + b"__cxx1112basic_string")
    assert module.scan(tmp_path) == []
    artifact.write_bytes(b"Authorization: Bearer " + b"gh" + b"s_" + b"a" * 36)
    assert module.scan(tmp_path) == ["Possible credential in vendor.pyd; value redacted"]
