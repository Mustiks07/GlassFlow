"""No sockets or credentials. Verify the live exam single-use budget and failure evidence."""

import json

import httpx
import pytest

from glassflow.modules.intelligence.evaluation.night_live import CAP, MODEL, Evidence, run
from glassflow.modules.intelligence.providers.basisweb import API_URL

from .conftest import PACK


@pytest.mark.parametrize(("status", "retry", "reason"), [(401, None, "auth"), (402, None, "budget"),
                                                          (429, "400", "long_retry_after")])
def test_provider_failure_after_preflight_stops_exam(tmp_path, status, retry, reason):
    out = tmp_path / "evidence"
    calls = []
    mock_secret = "synthetic-night-test-credential"
    def handle(request):
        assert str(request.url) == API_URL
        assert request.headers["Authorization"] == "Bearer " + mock_secret
        body = json.loads(request.content)
        assert body["model"] == MODEL and body["max_tokens"] <= 256
        reservation = json.loads((out / "quota.json").read_text(encoding="utf8"))
        assert reservation["phase"] == "reserved_before_send" and 123 < reservation["cumulative_debit"] <= CAP
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(200, json={"model": MODEL, "choices": [{"message": {"content": "ok"}}],
                                              "usage": {"prompt_tokens": 10, "completion_tokens": 1}})
        return httpx.Response(status, headers={"Retry-After": retry} if retry else {},
                              json={"error": {"message": mock_secret}})
    report = run(PACK, out, secret=mock_secret, offline=False, prior_debit=123, transport=httpx.MockTransport(handle))
    assert len(calls) == 2 and report["stop_reason"] == reason
    assert report["status"] == "BLOCKED" and report["finished_cases"] == 1
    assert report["acceptance"]["not_run"] == 36
    assert report["effective_correct"] == 1 and report["turn_paths"] == {"fallback": 1}
    assert report["cumulative_debit"] > 123 and report["cost_usd"] is None
    assert mock_secret not in "".join(p.read_text(encoding="utf8") for p in out.iterdir())
    with pytest.raises(FileExistsError):
        Evidence(out, mock_secret)


def test_exhausted_cumulative_debit_prevents_first_network_call(tmp_path):
    def handle(_request):
        pytest.fail("quota exhausted, HTTP transport must remain unused")
    report = run(PACK, tmp_path / "cap", secret="synthetic-night-only", offline=False, prior_debit=CAP,
                 transport=httpx.MockTransport(handle))
    assert report["finished_cases"] == 0 and report["cumulative_debit"] == CAP
    assert report["status"] == "BLOCKED" and report["stop_reason"] == "preflight_failed_budget"
    assert report["preflight_calls"][0]["latency_ms"] is None
