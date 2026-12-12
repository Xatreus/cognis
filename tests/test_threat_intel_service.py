from app.threat_intel.service import _extract_cves, _kev_index


def test_kev_index_normalizes_cve_ids():
    index = _kev_index(
        {
            "vulnerabilities": [
                {
                    "cveID": "CVE-2024-1234",
                    "dateAdded": "2024-01-01",
                    "dueDate": "2024-02-01",
                    "knownRansomwareCampaignUse": "Known",
                }
            ]
        }
    )
    assert index["CVE-2024-1234"]["known_ransomware_campaign_use"] == "Known"


def test_kev_index_rejects_unexpected_payload():
    import pytest

    from app.threat_intel.service import ThreatIntelProviderError

    with pytest.raises(ThreatIntelProviderError):
        _kev_index({})


def test_extract_cves_ignores_non_cve_aliases():
    assert _extract_cves({"aliases": ["GHSA-abcd-1234", "CVE-2024-9999", 3]}) == ["CVE-2024-9999"]
