"""The MCP server: four tools over the HMO Licence API.

Runs two ways:
    hmo-mcp-sample          on your own computer, for Claude Desktop, Claude Code and Cursor
    hmo-mcp-sample --http   as a web server you can deploy
"""

import argparse
import hmac
import os
import re
import sys
from datetime import UTC, date, datetime
from typing import Annotated, Any

import httpx2
import uvicorn
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import Field
from starlette.responses import JSONResponse

from . import __version__
from .api import call
from .councils import slug_for

INSTRUCTIONS = """\
Checks UK HMO (House in Multiple Occupation) licences using council registers.

Which tool to use:
- One property, with a house number or name: check_hmo_licence
- Every HMO licence on record at a postcode: list_hmo_licences_in_postcode
- Everything held about one licence: get_hmo_licence_details
- Lookups are failing and you want to know if the service is up: check_hmo_service_status

Records can be old. If an answer says "This licence has expired", tell the user, and do not call the property
licensed because of it, even if "licensed" is true.

Not every UK council is covered. When nothing is found, say that no record was found. Never tell the user a
property is unlicensed, or that a landlord is breaking the law, from these results alone.
"""

NOT_FOUND_NOTE = (
    "No record was found. This does not prove the property has no licence: the council may not be covered, the "
    "address may be written differently, or its register may have changed. Ask the council to be certain."
)
MATCH_NOTE = (
    "House numbers are matched loosely, so '12' can match 'Flat 1, 12'. Check address_matched is the property you meant."
)
EXPIRED_NOTE = (
    "This licence has expired. It ended on {date}. It may have been renewed since: this is the council's register as "
    "it was when last copied. Ask the council to be certain."
)

POSTCODE = re.compile(r"([A-Z]{1,2}[0-9][A-Z0-9]?)([0-9][A-Z]{2})")
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=True)

Postcode = Annotated[
    str,
    Field(description="Full UK postcode, for example 'OX4 1AA'. Part postcodes such as 'OX4' do not work.", max_length=12),
]


def clean_postcode(value: str) -> str:
    match = POSTCODE.fullmatch(re.sub(r"\s+", "", value).upper())
    if not match:
        raise ToolError("That is not a full UK postcode. Give the whole postcode, for example 'OX4 1AA'.")
    return f"{match[1]} {match[2]}"


def required(value: str, message: str) -> str:
    value = value.strip()
    if not value:
        raise ToolError(message)
    return value


def build_server(transport: httpx2.AsyncBaseTransport | None = None) -> MCPServer:
    """Create the server. Tests pass a fake `transport` so nothing reaches the real API."""
    server = MCPServer(
        "hmo-licences",
        title="UK HMO licences",
        instructions=INSTRUCTIONS,
        version=__version__,
        log_level="WARNING",
    )

    @server.tool(title="Check one property for an HMO licence", annotations=READ_ONLY)
    async def check_hmo_licence(
        postcode: Postcode,
        house: Annotated[
            str, Field(description="House number or name only, for example '12', '12A' or 'Flat 1, 12'.", max_length=100)
        ],
    ) -> dict[str, Any]:
        """Check whether one UK property is on a council's register of licensed HMOs.

        Use this when you know the postcode and the house number or name. When a licence is found it returns the
        matched address, council, licence number, expiry date and the most people and households allowed.
        "licensed": false means no current licence was found, not that the property is unlicensed. Always read the
        note: it says if the licence has expired.
        """
        body = {
            "postcode": clean_postcode(postcode),
            "house": required(house, "Give the house number or name. To see a whole postcode, use list_hmo_licences_in_postcode."),
        }
        found = await call("POST", "/hmo-check", body, transport=transport)
        expired = expired_note(found)
        if expired:
            note = f"{expired} {MATCH_NOTE}"
        else:
            note = MATCH_NOTE if found.get("licensed") else NOT_FOUND_NOTE
        return {**with_slug(found), "note": note}

    @server.tool(title="List licensed HMOs in a postcode", annotations=READ_ONLY)
    async def list_hmo_licences_in_postcode(postcode: Postcode) -> dict[str, Any]:
        """List every HMO licence on record at one full UK postcode, including expired ones.

        Use this for a street or area question, or when you do not have a house number. Returns a count and, for
        each property, the address, licence number, licence type, expiry date and occupancy limits. Expired licences
        carry a note saying so, and count includes them. Pass a
        licence_number and the council_slug to get_hmo_licence_details for the full record.
        """
        found = with_slug(await call("POST", "/hmo-by-postcode", {"postcode": clean_postcode(postcode)}, transport=transport))
        if not found.get("count"):
            return {**found, "note": NOT_FOUND_NOTE}
        return {**found, "results": [with_expired_note(record) for record in found.get("results") or []]}

    @server.tool(title="Get the full record for one HMO licence", annotations=READ_ONLY)
    async def get_hmo_licence_details(
        licence_number: Annotated[
            str, Field(description="Licence number exactly as another tool returned it.", max_length=200)
        ],
        council: Annotated[
            str,
            Field(
                description="The council that issued it: its name ('Oxford City Council') or its council_slug ('oxford').",
                max_length=200,
            ),
        ],
    ) -> dict[str, Any]:
        """Get everything on record for one HMO licence, by licence number and council.

        Use this after check_hmo_licence or list_hmo_licences_in_postcode has given you a licence number. Adds the
        start date, licence conditions and licence holder where the council publishes them. The licence holder can
        be a private person, so share the name only if the user asked for it.
        """
        body = {
            "licence_number": required(licence_number, "Give the licence number."),
            "council": slug_for(required(council, "Give the council that issued the licence.")),
        }
        return with_expired_note(with_slug(await call("POST", "/hmo-licence-details", body, transport=transport)))

    @server.tool(title="Check the HMO service is up", annotations=READ_ONLY)
    async def check_hmo_service_status() -> dict[str, Any]:
        """Check whether the HMO Licence API is running. It does not look up any property or test the API key.

        Use this only when another tool has failed. It is free and does not use the key's monthly quota.
        """
        return await call("GET", "/health", needs_key=False, transport=transport)

    return server


def with_slug(found: dict[str, Any]) -> dict[str, Any]:
    """Add council_slug, which the details lookup needs but the API does not return."""
    council = found.get("council")
    return {**found, "council_slug": slug_for(council)} if council else found


def expired_note(record: dict[str, Any]) -> str | None:
    """The plain note for a licence past its expiry date. A licence still counts on the date itself."""
    try:
        ends = date.fromisoformat(record.get("expiry_date") or "")
    except (TypeError, ValueError):
        return None
    if ends >= datetime.now(UTC).date():
        return None
    return EXPIRED_NOTE.format(date=f"{ends.day} {ends:%B %Y}")


def with_expired_note(record: dict[str, Any]) -> dict[str, Any]:
    note = expired_note(record)
    return {**record, "note": note} if note else record


class RequireToken:
    """Refuse every web request without the right access token, except the health check."""

    def __init__(self, app: Any, token: str) -> None:
        self.app = app
        self.expected = f"Bearer {token}".encode()

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "http":
            if scope["path"] == "/health":
                return await JSONResponse({"status": "ok"})(scope, receive, send)
            sent = dict(scope["headers"]).get(b"authorization", b"")
            if not hmac.compare_digest(sent, self.expected):
                refused = JSONResponse(
                    {"error": "unauthorized", "detail": "Send the header: Authorization: Bearer <MCP_ACCESS_TOKEN>"},
                    status_code=401,
                )
                return await refused(scope, receive, send)
        await self.app(scope, receive, send)


def build_http_app(server: MCPServer, token: str) -> RequireToken:
    app = server.streamable_http_app(
        stateless_http=True,
        json_response=True,
        # The access token does the job of the Host check, which would need your domain name.
        # Requests from web pages (which send an Origin header) are still refused.
        transport_security=TransportSecuritySettings(validate_host=False),
    )
    return RequireToken(app, token)


def main() -> None:
    parser = argparse.ArgumentParser(prog="hmo-mcp-sample", description="MCP server for the HMO Licence API.")
    parser.add_argument("--http", action="store_true", help="run as a web server instead of over stdio")
    args = parser.parse_args()

    # Printed to stderr, because stdout carries the MCP messages.
    if not os.environ.get("HMO_API_KEY", "").strip():
        print("Warning: HMO_API_KEY is not set. Lookups will fail until it is.", file=sys.stderr)

    if not args.http:
        build_server().run()
        return

    token = os.environ.get("MCP_ACCESS_TOKEN", "").strip()
    if len(token) < 24 or not token.isascii():
        sys.exit(
            "MCP_ACCESS_TOKEN must be set to at least 24 characters. Without it anyone who finds this server "
            "could use up your API key. Make one with: openssl rand -hex 32"
        )
    uvicorn.run(
        build_http_app(build_server(), token),
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        log_level="warning",
    )


if __name__ == "__main__":
    main()
