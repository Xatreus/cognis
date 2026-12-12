import asyncio

import pytest

from app.assessment.lab import CATALOG
from app.assessment.results import execute
from app.inference.mesh import simulate, validate
from app.inference.providers import PROVIDERS, ProviderError, settings


@pytest.mark.parametrize("name", list(PROVIDERS))
def test_contracts(name):
    job = {"id": "j", "checks": [execute(CATALOG["approval"], "baseline", "j")]}
    result = asyncio.run(simulate(job, strategy="manual", provider=name))
    assert (
        result["analyses"][0]["interpretation"]["review"][0]["finding_id"]
        == job["checks"][0]["finding"]["id"]
    )
    assert result["events"][0]["source"] == "simulated"


@pytest.mark.parametrize(
    "fault", ["timeout", "rate_limit", "outage", "invalid", "recovery", "all_down"]
)
def test_resilience(fault):
    r = asyncio.run(simulate({"id": "j", "checks": []}, fault))
    assert r["available"] == (fault != "all_down")
    assert len(r["events"]) <= 8
    if fault == "recovery":
        assert r["events"][0]["circuit_before"] == "half-open"
    if fault == "all_down":
        assert not r["analyses"]


def test_rejects_invented_citation_and_unverified_providers():
    with pytest.raises(ProviderError):
        validate(
            {"review": [{"finding_id": "invented", "evidence_id": "none", "recommendation": "x"}]},
            [],
        )
    assert all(not p["eligible"] for p in settings())


@pytest.mark.parametrize(
    "strategy,expected",
    [
        ("priority", "groq"),
        ("latency", "cloudflare"),
        ("reliability", "nvidia"),
        ("capability", "gemini"),
        ("balanced", "gemini"),
        ("manual", "cohere"),
    ],
)
def test_seeded_ranking_and_consensus(strategy, expected):
    data = asyncio.run(
        simulate(
            {"id": "fixture", "checks": []}, strategy=strategy, provider="cohere", consensus=True
        )
    )
    assert data["events"][0]["provider"] == expected
    assert all(e["source"] == "simulated" for e in data["events"])
    if strategy == "manual":
        assert len(data["analyses"]) == 1 and data["agreement"] is None
    else:
        assert len(data["analyses"]) == 2 and data["agreement"] is True


@pytest.mark.parametrize("name", list(PROVIDERS))
def test_error_envelopes_are_bounded_and_sanitized(name):
    import httpx

    from app.inference.providers import Adapter

    cases = [
        (401, b"fixture-secret", "authentication"),
        (403, b"fixture-secret", "authentication"),
        (429, b"fixture-secret", "rate_limit"),
        (503, b"fixture-secret", "outage"),
        (302, b"fixture-secret", "request"),
        (200, b"{}", "schema"),
        (200, b"x" * 32769, "schema"),
    ]

    async def run():
        for code, body, expected in cases:

            def reply(request, status=code, content=body):
                return httpx.Response(status, content=content)

            async with httpx.AsyncClient(
                transport=httpx.MockTransport(reply), trust_env=False
            ) as client:
                with pytest.raises(ProviderError) as err:
                    await Adapter(name).infer(
                        client, "fixture-v1", "fixture-secret", "test", account="0" * 32, mock=True
                    )
                assert err.value.kind == expected
                assert "fixture-secret" not in str(err.value)

    asyncio.run(run())


def test_demo_denies_network_even_with_configured_values(monkeypatch):
    from app.config import mode
    from app.inference.eligibility import eligible

    for name in PROVIDERS:
        assert eligible(name, "fixture", "fixture-secret") is False
    monkeypatch.setenv("COGNIS_FREE_ONLY", "false")
    with pytest.raises(ValueError, match="FREE_ONLY"):
        mode()
    monkeypatch.setenv("COGNIS_FREE_ONLY", "true")
    monkeypatch.setenv("COGNIS_MODE", "other")
    with pytest.raises(ValueError, match="COGNIS_MODE"):
        mode()
