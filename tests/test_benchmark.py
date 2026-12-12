import asyncio

from app.assessment.frameworks import coverage
from app.inference.providers import PROVIDERS
from scripts.benchmark import benchmark


def test_labels_mock_contract_metrics_and_scope():
    result = asyncio.run(benchmark())
    assert result["samples"] == len(result["labels"]) == 6
    assert result["deterministic"]["accuracy"] == 1
    assert result["live"] is None
    assert result["mocked_fallback_success_rate"] == 1
    assert result["mocked_success_rate"] == 1
    assert {r["provider"] for r in result["mocked"]} == set(PROVIDERS)
    for provider in result["mocked"]:
        assert provider["grounding"] == provider["remediation_match_rate"] == 1
        assert provider["unsupported_claim_rate"] == 0
        assert provider["tokens"] is None
    report = coverage([{"check_id": "approval", "outcome": "fail"}])
    assert report["checks"]["approval"]["status"] == "tested"
    assert report["checks"]["oversight"]["status"] == "untested"
    assert {r["status"] for r in report["risks"]} == {
        "partially tested",
        "untested",
        "not applicable",
    }
    assert report["risks"][-1]["scope_reason"]
