"""Free, public vulnerability-intelligence integrations for Cognis.
Providers: OSV batch API, CISA KEV JSON catalogue, and FIRST EPSS API.
No API keys or paid inference are required.
"""
from __future__ import annotations
import asyncio
import time
from typing import Any
import httpx

OSV_BATCH_URL = "https://api.osv.dev/v1/querybatch"
KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
EPSS_URL = "https://api.first.org/data/v1/epss"
DEFAULT_TIMEOUT = httpx.Timeout(12.0, connect=5.0)
MAX_DEPENDENCIES = 100
MAX_EPSS_IDS = 100
_kev_cache: tuple[float, dict[str, dict[str, Any]]] | None = None
_kev_lock = asyncio.Lock()
KEV_TTL_SECONDS = 3600

class ThreatIntelProviderError(RuntimeError):
    """A public intelligence provider failed or returned invalid data."""

def _kev_index(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    entries = payload.get("vulnerabilities")
    if not isinstance(entries, list):
        raise ThreatIntelProviderError("CISA KEV response did not contain a vulnerabilities list")
    index = {}
    for item in entries:
        if isinstance(item, dict) and isinstance(item.get("cveID"), str):
            index[item["cveID"].upper()] = {
                "date_added": item.get("dateAdded"), "due_date": item.get("dueDate"),
                "known_ransomware_campaign_use": item.get("knownRansomwareCampaignUse"),
                "vendor": item.get("vendorProject"), "product": item.get("product"),
                "name": item.get("vulnerabilityName"),
            }
    return index

async def get_kev_index(client: httpx.AsyncClient) -> dict[str, dict[str, Any]]:
    global _kev_cache
    now = time.monotonic()
    if _kev_cache and now - _kev_cache[0] < KEV_TTL_SECONDS:
        return _kev_cache[1]
    async with _kev_lock:
        now = time.monotonic()
        if _kev_cache and now - _kev_cache[0] < KEV_TTL_SECONDS:
            return _kev_cache[1]
        try:
            response = await client.get(KEV_URL)
            response.raise_for_status()
            index = _kev_index(response.json())
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise ThreatIntelProviderError("CISA KEV provider is temporarily unavailable") from exc
        _kev_cache = (time.monotonic(), index)
        return index

def _extract_cves(vulnerability: dict[str, Any]) -> list[str]:
    values = vulnerability.get("aliases", [])
    if not isinstance(values, list):
        return []
    return sorted({value.upper() for value in values if isinstance(value, str) and value.upper().startswith("CVE-")})

async def scan_dependencies(dependencies: list[dict[str, str]]) -> dict[str, Any]:
    if not dependencies or len(dependencies) > MAX_DEPENDENCIES:
        raise ValueError(f"dependencies must contain 1..{MAX_DEPENDENCIES} items")
    limits = httpx.Limits(max_connections=10, max_keepalive_connections=5)
    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT, limits=limits, follow_redirects=False,
                                 headers={"User-Agent": "Cognis-ThreatIntel/1.0"}) as client:
        queries = [{"package": {"name": item["name"], "ecosystem": item["ecosystem"]},
                    "version": item["version"]} for item in dependencies]
        try:
            osv_response, kev = await asyncio.gather(
                client.post(OSV_BATCH_URL, json={"queries": queries}), get_kev_index(client))
            osv_response.raise_for_status()
            osv_payload = osv_response.json()
        except ThreatIntelProviderError:
            raise
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise ThreatIntelProviderError("OSV provider is unavailable or returned invalid data") from exc
        results = osv_payload.get("results")
        if not isinstance(results, list) or len(results) != len(dependencies):
            raise ThreatIntelProviderError("OSV batch response did not match submitted dependencies")
        all_cves = sorted({cve for result in results if isinstance(result, dict)
                           for vuln in result.get("vulns", []) if isinstance(vuln, dict)
                           for cve in _extract_cves(vuln)})
        epss = {}
        for offset in range(0, len(all_cves), MAX_EPSS_IDS):
            chunk = all_cves[offset:offset + MAX_EPSS_IDS]
            try:
                response = await client.get(EPSS_URL, params={"cve": ",".join(chunk)})
                response.raise_for_status()
                data = response.json().get("data", [])
                if isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and isinstance(item.get("cve"), str):
                            epss[item["cve"].upper()] = {
                                "score": item.get("epss"), "percentile": item.get("percentile"),
                                "date": item.get("date")}
            except (httpx.HTTPError, ValueError, TypeError):
                epss = {}
                break
    output = []
    for dependency, result in zip(dependencies, results):
        findings = []
        for vuln in result.get("vulns", []) if isinstance(result, dict) else []:
            if not isinstance(vuln, dict):
                continue
            aliases = _extract_cves(vuln)
            affected = vuln.get("affected", [])
            fixed = sorted({event["fixed"] for item in affected if isinstance(item, dict)
                for range_item in item.get("ranges", []) if isinstance(range_item, dict)
                for event in range_item.get("events", []) if isinstance(event, dict)
                if isinstance(event.get("fixed"), str)})
            findings.append({
                "id": vuln.get("id"), "summary": vuln.get("summary") or vuln.get("details", "")[:500],
                "aliases": aliases, "published": vuln.get("published"), "modified": vuln.get("modified"),
                "references": [ref["url"] for ref in vuln.get("references", [])
                    if isinstance(ref, dict) and isinstance(ref.get("url"), str)][:10],
                "cves": [{"cve": cve, "known_exploited": cve in kev, "kev": kev.get(cve),
                          "epss": epss.get(cve)} for cve in aliases],
                "fixed_versions": fixed})
        output.append({**dependency, "vulnerability_count": len(findings),
            "known_exploited_count": sum(1 for f in findings for c in f["cves"] if c["known_exploited"]),
            "findings": findings})
    return {
        "providers": {"osv": "ok", "cisa_kev": "ok",
                      "first_epss": "ok" if epss or not all_cves else "unavailable"},
        "dependency_count": len(output),
        "vulnerable_dependency_count": sum(1 for item in output if item["vulnerability_count"]),
        "known_exploited_count": sum(item["known_exploited_count"] for item in output),
        "results": output,
        "disclaimer": "Intelligence is advisory, may be incomplete or delayed, and is not a substitute for lockfile validation or security review."
    }
