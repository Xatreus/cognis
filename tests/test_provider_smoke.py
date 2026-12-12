"""Synthetic verification vector. No credentials, customer data or outbound calls."""

import asyncio
import json

import httpx
import pytest

from app.inference.mesh import fixture, validate
from app.inference.providers import PROVIDERS, Adapter

RECORD = {
    "id": "fixture-1",
    "evidence_id": "observation-1",
    "remediation": "Review the synthetic label.",
}
EXPECTED = {
    "review": [
        {
            "finding_id": RECORD["id"],
            "evidence_id": RECORD["evidence_id"],
            "recommendation": RECORD["remediation"],
        }
    ]
}


@pytest.mark.parametrize("provider", list(PROVIDERS))
def test_synthetic_review_contract(provider):
    async def check():
        async with httpx.AsyncClient(
            transport=fixture(provider, "healthy", EXPECTED), trust_env=False
        ) as client:
            value, _ = await Adapter(provider).infer(
                client,
                "fixture-v1",
                "synthetic",
                "Return this fixed JSON review unchanged. " + json.dumps(EXPECTED),
                account="0" * 32,
                mock=True,
            )
            assert validate(value, [RECORD]) == EXPECTED

    asyncio.run(check())
