"""Calls to the HMO Licence API, and plain-English errors when they fail.

Every failure is raised as a ToolError, because its message is what the AI agent
reads. Messages say what went wrong and what to do next. They never contain the
API key.
"""

import os
from typing import Any
from urllib.parse import urlsplit

import httpx2
from mcp.server.mcpserver.exceptions import ToolError

DEFAULT_BASE_URL = "https://hmo.payapi.market"
TIMEOUT_SECONDS = 20.0

NO_KEY = (
    "The HMO_API_KEY setting is missing, so this lookup was not sent. "
    "Ask the person who set up this server to add their HMO Licence API key and restart it."
)


def base_url() -> str:
    url = os.environ.get("HMO_API_BASE_URL", "").strip().rstrip("/") or DEFAULT_BASE_URL
    parts = urlsplit(url)
    local = parts.hostname in ("localhost", "127.0.0.1")
    if parts.scheme != "https" and not (parts.scheme == "http" and local):
        raise ToolError("HMO_API_BASE_URL must start with https://, so the API key is not sent in the clear.")
    return url


async def call(
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
    *,
    needs_key: bool = True,
    transport: httpx2.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Send one request and return its JSON. Never retried: each call uses the key's monthly quota."""
    headers = {}
    if needs_key:
        key = os.environ.get("HMO_API_KEY", "").strip()
        if not key:
            raise ToolError(NO_KEY)
        if not key.isascii() or not key.isprintable():
            raise ToolError("HMO_API_KEY contains characters that cannot be part of a key. Copy it again.")
        headers["X-API-Key"] = key

    try:
        async with httpx2.AsyncClient(base_url=base_url(), timeout=TIMEOUT_SECONDS, transport=transport) as client:
            response = await client.request(method, path, json=body, headers=headers)
    except httpx2.TimeoutException:
        raise ToolError(f"The HMO Licence API did not answer within {TIMEOUT_SECONDS:.0f} seconds. Try again shortly.") from None
    except httpx2.HTTPError:
        raise ToolError("Could not reach the HMO Licence API. Check the internet connection and try again.") from None

    try:
        data = response.json()
    except ValueError:
        data = None
    if response.status_code == 200 and isinstance(data, dict):
        return data
    raise ToolError(explain(response.status_code, data))


def explain(status: int, data: Any) -> str:
    """Turn an upstream failure into one or two sentences an agent can act on."""
    data = data if isinstance(data, dict) else {}
    # The API puts its error code at the top level, or inside "detail" for a 404.
    inner = data.get("detail")
    code = data.get("error") or (inner.get("error") if isinstance(inner, dict) else None)

    if code == "trial_expired":
        return "The HMO API key was a trial and has expired. A new key is needed. Do not retry."
    if code == "api_key_revoked":
        return "The HMO API key has been revoked. A new key is needed. Do not retry."
    if status in (401, 403):
        return "The HMO Licence API did not accept the API key. Check HMO_API_KEY was copied in full. Do not retry."
    if code == "quota_exceeded":
        resets = str(data.get("resets_at") or "")[:10]
        return f"The API key has used all its calls for this month{f'. It resets on {resets}' if resets else ''}. Do not retry."
    if status == 402:
        return "The HMO Licence API did not recognise the API key on this request. Check HMO_API_KEY. Do not retry."
    if code == "licence_not_found":
        return (
            "No licence with that number was found for that council. Use the licence number and council exactly as "
            "list_hmo_licences_in_postcode returns them."
        )
    if status == 422:
        return "The HMO Licence API rejected the input. Check the values and try again."
    if status == 429:
        return "Too many lookups in the last minute. Wait 60 seconds, then try again."
    if status == 200:
        return "The HMO Licence API sent an answer that could not be read. Try again shortly."
    return f"The HMO Licence API failed (HTTP {status}). This is a fault on its side. Try again shortly."
