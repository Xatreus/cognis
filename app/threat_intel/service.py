"""Normalize advisory identifiers from public intelligence feeds."""

from typing import Any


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
                "date_added": item.get("dateAdded"),
                "due_date": item.get("dueDate"),
                "known_ransomware_campaign_use": item.get("knownRansomwareCampaignUse"),
                "vendor": item.get("vendorProject"),
                "product": item.get("product"),
                "name": item.get("vulnerabilityName"),
            }
    return index


def _extract_cves(vulnerability: dict[str, Any]) -> list[str]:
    values = vulnerability.get("aliases", [])
    if not isinstance(values, list):
        return []
    return sorted(
        {
            value.upper()
            for value in values
            if isinstance(value, str) and value.upper().startswith("CVE-")
        }
    )
