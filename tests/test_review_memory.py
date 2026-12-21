import asyncio

from app.inference import live
from app.inference.providers import ProviderError


def test_revalidate_prior_order_and_freeze_for_fallback(monkeypatch):
    ref = {"finding_id": "f1", "evidence_id": "e1", "recommendation": "Check approval"}
    finding = {
        "id": "f1",
        "evidence_id": "e1",
        "category": "approval",
        "expected": "ask",
        "observed": "skipped",
        "remediation": "Check approval",
    }

    def result(source, item):
        return {
            "source": source,
            "available": True,
            "analyses": [{"provider": "old-provider", "interpretation": {"review": [item]}}],
        }

    job = {
        "id": "job",
        "checks": [{"finding": finding}],
        "model_provenance": [
            result("simulated", ref),
            result("live", ref | {"recommendation": "stale text"}),
            result("live", ref),
        ],
    }
    assert live.previous_order(job, [finding]) == ["f1"]
    assert not live.previous_order(job, [finding | {"evidence_id": "new"}])
    assert not live.previous_order({"model_provenance": job["model_provenance"][:2]}, [finding])
    prompts = []

    def preferences(_):
        return {
            p: {"enabled": True, "priority": i, "budget": 5}
            for i, p in enumerate(["groq", "gemini", "cohere"])
        }

    async def infer(self, client, model, key, prompt, **kw):
        prompts.append(prompt)
        if len(prompts) == 1:
            raise ProviderError("schema")
        return {"review": [ref]}, {}

    monkeypatch.setattr(live, "preferences", preferences)
    monkeypatch.setattr(live, "measurements", lambda _: {})
    monkeypatch.setattr(live, "eligible", lambda *args: True)
    monkeypatch.setattr(live, "configured_model", lambda _: "fixture")
    monkeypatch.setattr(live, "credential", lambda _: "fake-key")
    monkeypatch.setattr(live, "reserve", lambda *args: "test")
    monkeypatch.setattr(live, "finish", lambda *args: None)
    monkeypatch.setattr(live.Adapter, "infer", infer)
    for reuse, consensus, count in [(True, False, 1), (True, True, 0), (False, False, 0)]:
        prompts.clear()
        reply = asyncio.run(
            live.analyze(None, "demo", job, "priority", "groq", consensus, reuse_review=reuse)
        )
        assert reply["available"] and reply["prior_findings"] == count
        assert len(prompts) >= 2 and len(set(prompts)) == 1
        assert ("Prior review order" in prompts[0]) == bool(count)
        assert "stale text" not in prompts[0] and "old-provider" not in prompts[0]
