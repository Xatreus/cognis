import asyncio

import httpx

from app.threat_intel.inventory import assess_inventory


def test_partial_advisories_with_kev_offline():
    dep = {"ecosystem": "PyPI", "name": "fixture-store", "version": "1.0"}

    def reply(req):
        if req.url.host == "api.osv.dev":
            return httpx.Response(
                200,
                json={
                    "vulns": [
                        {
                            "id": "FIXTURE",
                            "aliases": ["CVE-2020-0000"],
                            "affected": [
                                {
                                    "package": {"ecosystem": "PyPI", "name": "fixture-store"},
                                    "ranges": [{"events": [{"fixed": "2"}]}],
                                }
                            ],
                        }
                    ]
                },
            )
        return httpx.Response(503)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            offline = await assess_inventory([dep], client, False)
            assert offline["providers"]["osv"] == "offline"
            result = await assess_inventory([dep], client, True)
            assert result["providers"]["cisa_kev"] == "unavailable"
            match = result["results"][0]["advisories"][0]
            assert match["fixed_versions"] == ["2"]
            assert match["cves"][0]["kev"] is None

    asyncio.run(run())


def test_declared_inventory_api_is_offline_by_default(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app

    monkeypatch.setenv("COGNIS_DATABASE_PATH", str(tmp_path / "inventory.db"))
    dep = {"ecosystem": "PyPI", "name": "fixture-store", "version": "1.0"}
    with TestClient(app) as client:
        result = client.post("/threat-intel/scan", json={"dependencies": [dep]})
        assert result.status_code == 200 and result.json()["providers"]["osv"] == "offline"
        assert (
            client.post("/threat-intel/scan", json={"dependencies": [dep] * 21}).status_code == 422
        )
