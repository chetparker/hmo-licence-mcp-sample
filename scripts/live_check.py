"""Run every tool against the real HMO Licence API and write TEST-RESULTS.md.

    uv run --env-file .env python scripts/live_check.py "<a postcode with a licensed HMO>"

Uses up to 3 calls of the key's quota. The key, addresses, licence numbers, names and licence conditions are not
written to the file, and the postcode you searched is written as a neutral label, so the results cannot be tied
to a street.
"""

import asyncio
import json
import os
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from mcp import Client, StdioServerParameters

from hmo_mcp.api import base_url

POSTCODE_LABEL = "[the postcode searched]"
PRIVATE = {"address", "address_matched", "licence_number", "licensee_name", "conditions", "house"}
OUT = Path(__file__).resolve().parent.parent / "TEST-RESULTS.md"


def hide(value):
    """Blank the private fields, keeping the shape of the answer."""
    if isinstance(value, dict):
        return {k: "[removed]" if k in PRIVATE and v else hide(v) for k, v in value.items()}
    if isinstance(value, list):
        return [hide(v) for v in value]
    return value


def show(value):
    value = hide(value)
    if isinstance(value, dict) and len(value.get("results") or []) > 2:
        extra = len(value["results"]) - 2
        value = {**value, "results": [*value["results"][:2], f"({extra} more, left out here)"]}
    return json.dumps(value, indent=2, ensure_ascii=False)


def hide_postcode(text: str, postcode: str) -> str:
    """Swap every spelling of the searched postcode ('OX4 1AA', 'ox41aa', 'OX4  1AA') for a neutral label."""
    letters = re.sub(r"\s+", "", postcode)
    if not letters:
        return text
    pattern = r"\s*".join(map(re.escape, letters))
    return re.sub(rf"(?<![A-Za-z0-9]){pattern}(?![A-Za-z0-9])", POSTCODE_LABEL, text, flags=re.IGNORECASE)


def house_from(address: str) -> str:
    """'Flat 1, 12 Example Road, Oxford' gives 'Flat 1, 12'. A named house gives its name."""
    match = re.match(r"\s*((?:(?:flat|unit|apartment|room)\s+\w+[\s,]+)?\d+[a-z]?)\b", address, re.IGNORECASE)
    return match[1] if match else address.split(",")[0].strip()


async def main(postcode: str) -> int:
    key = os.environ.get("HMO_API_KEY", "").strip()
    if not key:
        print("HMO_API_KEY is not set, so nothing was run and nothing was written.")
        return 2

    rows, sections = [], []
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "hmo_mcp.server"],
        env={k: v for k, v in os.environ.items() if k in ("PATH", "HMO_API_KEY", "HMO_API_BASE_URL")},
    )

    async with Client(server) as client:

        async def run(tool, args, good):
            start = time.perf_counter()
            result = await client.call_tool(tool, args)
            seconds = time.perf_counter() - start
            answer = result.structured_content or {}
            message = " ".join(getattr(b, "text", "") for b in result.content) if result.is_error else ""
            passed = not result.is_error and good(answer)
            rows.append(f"| `{tool}` | {'PASS' if passed else 'FAIL'} | {seconds:.2f}s |")
            shown = message if result.is_error else show(answer)
            sections.append(f"## {tool}\n\nSent:\n\n```json\n{show(args)}\n```\n\nGot back:\n\n```json\n{shown}\n```\n")
            print(f"{'PASS' if passed else 'FAIL'}  {tool}  {seconds:.2f}s  {message}")
            return passed, answer

        await run("check_hmo_service_status", {}, lambda a: a.get("status") == "ok")
        listed, found = await run("list_hmo_licences_in_postcode", {"postcode": postcode}, lambda a: a.get("count", 0) > 0)
        if listed:
            first = found["results"][0]
            await run(
                "check_hmo_licence",
                {"postcode": postcode, "house": house_from(first["address"])},
                lambda a: bool(a.get("licence_number")) and (a.get("licensed") is True or "has expired" in a.get("note", "")),
            )
            await run(
                "get_hmo_licence_details",
                {"licence_number": first["licence_number"], "council": found["council"]},
                lambda a: a.get("licence_number") == first["licence_number"] and "start_date" in a,
            )
        else:
            print(f"No licence to follow up at {postcode}. Try a postcode you know has a licensed HMO.")

    passed = sum("| PASS |" in row for row in rows)
    ok = passed == 4
    report = "\n".join(
        [
            "# Test results: live run",
            "",
            f"{passed} of 4 tools passed against {base_url()}, {datetime.now(UTC):%d %B %Y, %H:%M} UTC.",
            "",
            "Written by `scripts/live_check.py`. Real answers. The API key is never written here. Addresses, licence",
            'numbers, names and licence conditions are replaced with "[removed]", and the postcode searched with',
            f'"{POSTCODE_LABEL}".',
            "",
            "| Tool | Result | Time |",
            "|---|---|---|",
            *rows,
            "",
            *sections,
        ]
    )
    if key in report:
        print("The report contained the API key, so it was not written.")
        return 1
    report = hide_postcode(report, postcode)
    OUT.write_text(report, encoding="utf-8")
    print(f"\n{passed} of 4 passed. Wrote {OUT.name}")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].strip():
        print('Give one postcode, for example: python scripts/live_check.py "OX4 1AA"')
        sys.exit(2)
    sys.exit(asyncio.run(main(sys.argv[1])))
