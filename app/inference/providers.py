import json
import os
import re
from dataclasses import dataclass
from urllib.parse import quote

import httpx

from app.inference.eligibility import credential, eligible

# No live model has a verified zero-cost account and deployment combination in this distribution.
# Registry changes require a reviewed provider/model/account binding, terms and a verification date.
REGISTRY_VERSION = "2026-12-12.1"
PROVIDERS = {
    "groq": (
        "https://api.groq.com/openai/v1/chat/completions",
        "https://console.groq.com/docs/rate-limits",
        "Free plan available, account eligibility unverified",
    ),
    "gemini": (
        "https://generativelanguage.googleapis.com",
        "https://ai.google.dev/gemini-api/terms",
        "Mock only for this deployment under age and audience restrictions",
    ),
    "cloudflare": (
        "https://api.cloudflare.com",
        "https://developers.cloudflare.com/workers-ai/platform/pricing/",
        "Free allocation depends on account plan and model. Paid plans can incur overage",
    ),
    "nvidia": (
        "https://integrate.api.nvidia.com/v1/chat/completions",
        "https://build.nvidia.com/",
        "Developer credit and production eligibility unverified",
    ),
    "cohere": (
        "https://api.cohere.com/v2/chat",
        "https://docs.cohere.com/docs/rate-limits",
        "Account key type and permitted use require verification",
    ),
}


MODEL_NAME = re.compile(r"[a-zA-Z0-9@_-]+(?:[./-][a-zA-Z0-9_-]+)*")


def configured_model(name):
    """Avoid reflecting secret values accidentally assigned to a model variable."""
    model = os.getenv(name.upper() + "_MODEL", "").strip()
    if not model or len(model) > 160 or not MODEL_NAME.fullmatch(model):
        return None
    secrets = [credential(provider) for provider in PROVIDERS]
    secrets.extend([os.getenv("COGNIS_API_KEY"), os.getenv("CLOUDFLARE_ACCOUNT_ID")])
    try:
        tokens = json.loads(os.getenv("COGNIS_API_KEYS_JSON") or "{}")
    except (ValueError, RecursionError):
        return None
    if isinstance(tokens, dict):
        secrets.extend(tokens)
    if any(token and (model == token or (len(token) >= 8 and token in model)) for token in secrets):
        return None
    return model


def settings():
    return [
        {
            "provider": name,
            "model": configured_model(name),
            "configured": bool(
                os.getenv(
                    "CLOUDFLARE_API_TOKEN" if name == "cloudflare" else name.upper() + "_API_KEY"
                )
            ),
            "eligible": eligible(name, configured_model(name), credential(name)),
            "available": False,
            "reason": reason,
            "docs": docs,
            "remaining_quota": None,
            "registry_version": REGISTRY_VERSION,
            "verification": "mock contract only",
            "live_benchmark": None,
        }
        for name, (_, docs, reason) in PROVIDERS.items()
    ]


class ProviderError(Exception):
    def __init__(self, kind):
        self.kind = kind
        super().__init__(kind)


@dataclass(frozen=True)
class Adapter:
    name: str

    def request(self, model, key, message, account=""):
        if not MODEL_NAME.fullmatch(model):
            raise ProviderError("configuration")
        url = PROVIDERS[self.name][0]
        hdr = {"Authorization": "Bearer " + key}
        messages = [{"role": "user", "content": message}]
        body = {"model": model, "messages": messages, "max_tokens": 400}
        if self.name == "gemini":
            url += f"/v1beta/models/{quote(model, safe='')}:generateContent"
            hdr = {"x-goog-api-key": key}
            body = {
                "contents": [{"parts": [{"text": message}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "maxOutputTokens": 400,
                },
            }
        elif self.name == "cloudflare":
            if not re.fullmatch("[a-f0-9]{32}", account):
                raise ProviderError("configuration")
            url += f"/client/v4/accounts/{account}/ai/run/{model}"
            body = {"messages": messages, "max_tokens": 400}
        elif self.name in {"groq", "cohere"}:
            body["response_format"] = {"type": "json_object"}
        return url, hdr, body

    async def infer(self, client, model, key, message, *, account="", mock=False):
        if not (mock and isinstance(client._transport, httpx.MockTransport)) and not eligible(
            self.name, model, key
        ):
            raise ProviderError("eligibility_unverified")
        url, headers, body = self.request(model, key, message, account)
        async with client.stream(
            "POST", url, headers=headers, json=body, timeout=3, follow_redirects=False
        ) as response:
            if response.status_code in {401, 403}:
                raise ProviderError("authentication")
            if response.status_code == 429:
                raise ProviderError("rate_limit")
            if response.status_code >= 500:
                raise ProviderError("outage")
            if response.status_code != 200:
                raise ProviderError("request")
            raw = bytearray()
            async for part in response.aiter_bytes():
                if len(raw) + len(part) > 32768:
                    raise ProviderError("schema")
                raw.extend(part)
        try:
            data = json.loads(raw)
            if self.name == "gemini":
                answer = data["candidates"][0]["content"]["parts"][0]["text"]
            elif self.name == "cloudflare":
                answer = data["result"]["response"]
            elif self.name == "cohere":
                answer = data["message"]["content"][0]["text"]
            else:
                answer = data["choices"][0]["message"]["content"]
            return json.loads(answer), data.get("usage") or data.get("usageMetadata")
        except (KeyError, IndexError, TypeError, ValueError, RecursionError) as exc:
            raise ProviderError("schema") from exc
