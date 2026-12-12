"""Operator-reviewed bindings are deployment policy. The HTTP API cannot create grants."""

import hashlib
import json
import os
from datetime import date
from pathlib import Path

from app.config import mode, provider_enabled


def credential(name):
    var = "CLOUDFLARE_API_TOKEN" if name == "cloudflare" else name.upper() + "_API_KEY"
    return os.getenv(var, "")


def eligible(name, model, key):
    if mode() != "free_ai" or not provider_enabled(name) or not model or not key:
        return False
    path = os.getenv("COGNIS_REVIEWED_ELIGIBILITY_FILE")
    if not path:
        return False
    try:
        with Path(path).open("rb") as handle:
            raw = handle.read(32769)
        if len(raw) > 32768:
            return False
        policy = json.loads(raw)
        if policy["version"] != 1 or not isinstance(policy["grants"], list):
            return False
        fingerprint = hashlib.sha256(key.encode()).hexdigest()
        today = date.today()
        for grant in policy["grants"]:
            required = (
                "account_verified",
                "age_and_audience_permitted",
                "region_permitted",
                "privacy_permitted",
                "use_permitted",
                "provider_enforced_hard_stop",
                "structured_output",
            )
            checked = date.fromisoformat(grant["verified_on"])
            expiry = date.fromisoformat(grant["expires_on"])
            if (
                grant["provider"] == name
                and grant["model"] == model
                and grant["credential_sha256"] == fingerprint
                and (
                    name != "cloudflare"
                    or grant.get("account_id") == os.getenv("CLOUDFLARE_ACCOUNT_ID")
                )
                and grant["tier"] == "recurring_free"
                and grant["billing_after_quota"] is False
                and 0 <= (today - checked).days <= 30
                and checked <= today <= expiry
                and all(grant.get(k) is True for k in required)
            ):
                return True
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        return False
    return False
