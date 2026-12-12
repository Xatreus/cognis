"""Bounded advisory enrichment for a declared package inventory. No target execution."""

import asyncio
import json
import time

import httpx

from app.threat_intel.service import ThreatIntelProviderError, _extract_cves, _kev_index

OSV = "https://api.osv.dev/v1/query"
KEV = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
EPSS = "https://api.first.org/data/v1/epss"
KEV_CACHE = None


async def bounded(client, method, url, limit, **kwargs):
    async with client.stream(method, url, timeout=4, follow_redirects=False, **kwargs) as response:
        response.raise_for_status()
        body = bytearray()
        async for chunk in response.aiter_bytes():
            if len(body) + len(chunk) > limit:
                raise ValueError("Advisory response limit exceeded")
            body.extend(chunk)
    value = json.loads(body)
    if not isinstance(value, dict):
        raise TypeError("Invalid advisory object")
    return value


async def kev(client):
    global KEV_CACHE
    if KEV_CACHE and KEV_CACHE[0] > time.monotonic():
        return KEV_CACHE[1]
    value = _kev_index(await bounded(client, "GET", KEV, 4_000_000))
    KEV_CACHE = (time.monotonic() + 3600, value)
    return value


async def enrich(deps, client):
    errors = (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        httpx.HTTPError,
        ThreatIntelProviderError,
    )
    statuses = {"osv": "ok", "cisa_kev": "ok", "first_epss": "not requested"}
    try:
        known = await kev(client)
    except errors:
        known = None
        statuses["cisa_kev"] = "unavailable"
    results = []
    for dep in deps:
        matches = []
        status = "ok"
        try:
            payload = await bounded(
                client,
                "POST",
                OSV,
                512000,
                json={
                    "package": {"name": dep["name"], "ecosystem": dep["ecosystem"]},
                    "version": dep["version"],
                },
            )
            entries = payload.get("vulns", [])
            if not isinstance(entries, list):
                raise TypeError("Invalid advisory list")
            if payload.get("next_page_token") or len(entries) > 25:
                status = "partial"
            for item in entries[:25]:
                if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                    status = "partial"
                    continue
                fixes = set()
                for affected in item.get("affected", []):
                    if (
                        affected.get("package", {}).get("name") != dep["name"]
                        or affected["package"].get("ecosystem") != dep["ecosystem"]
                    ):
                        continue
                    for span in affected.get("ranges", []):
                        fixes.update(
                            event["fixed"]
                            for event in span.get("events", [])
                            if isinstance(event.get("fixed"), str)
                        )
                matches.append(
                    {
                        "id": item["id"][:120],
                        "fixed_versions": sorted(fixes)[:25],
                        "cves": [
                            {
                                "id": v,
                                "kev": v in known if known is not None else None,
                                "epss": None,
                            }
                            for v in _extract_cves(item)[:25]
                        ],
                    }
                )
        except errors:
            status = "unavailable" if not matches else "partial"
        if status != "ok":
            statuses["osv"] = "partial"
        results.append({**dep, "status": status, "advisories": matches})
    cves = sorted({c["id"] for d in results for a in d["advisories"] for c in a["cves"]})
    if cves:
        try:
            ids = cves[:100]
            data = await bounded(client, "GET", EPSS, 128000, params={"cve": ",".join(ids)})
            values = {r["cve"]: r["epss"] for r in data["data"] if isinstance(r, dict)}
            statuses["first_epss"] = "ok" if all(v in values for v in cves) else "partial"
            for dep in results:
                for advisory in dep["advisories"]:
                    for c in advisory["cves"]:
                        c["epss"] = values.get(c["id"])
        except errors:
            statuses["first_epss"] = "unavailable"
    return {"source": "advisory", "providers": statuses, "results": results}


async def assess_inventory(deps, client, online):
    if not online:
        return {
            "source": "offline inventory",
            "providers": {k: "offline" for k in ("osv", "cisa_kev", "first_epss")},
            "results": [{**d, "status": "not checked online", "advisories": []} for d in deps],
        }
    try:
        async with asyncio.timeout(15):
            return await enrich(deps, client)
    except TimeoutError:
        return {
            "source": "advisory",
            "providers": {"status": "deadline exceeded"},
            "results": [{**d, "status": "inconclusive", "advisories": []} for d in deps],
        }
