"""Each tool, called through a real MCP client, with the HMO API faked. No key or internet needed."""

import asyncio
import json
from datetime import UTC, datetime, timedelta

import httpx2
import pytest
from mcp import Client

from hmo_mcp.councils import COUNCILS, slug_for
from hmo_mcp.server import build_server

KEY = "test-key-not-real"
LICENCE = {
    "address": "12 Example Road, Oxford, OX4 1AA",
    "licence_number": "24/00001/HMO",
    "licence_type": "Mandatory",
    "expiry_date": "2029-03-15",
    "max_occupancy": 5,
    "max_households": 2,
}
FOUND = {"licensed": True, "address_matched": LICENCE["address"], "council": "Oxford City Council", **LICENCE}


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    monkeypatch.setenv("HMO_API_KEY", KEY)
    monkeypatch.delenv("HMO_API_BASE_URL", raising=False)


def run(tool, args=None, status=200, answer=None, fail=None):
    """Call one tool. Returns the MCP result and the requests that would have reached the API."""
    sent = []

    def upstream(request):
        sent.append(request)
        if fail:
            raise fail
        if isinstance(answer, str):
            return httpx2.Response(status, text=answer)
        return httpx2.Response(status, json=answer)

    async def go():
        async with Client(build_server(httpx2.MockTransport(upstream))) as client:
            return await client.call_tool(tool, args or {})

    return asyncio.run(go()), sent


def text(result):
    return " ".join(block.text for block in result.content)


CHECK = ("check_hmo_licence", {"postcode": "OX4 1AA", "house": "12"})


def test_agent_sees_four_well_described_read_only_tools():
    async def go():
        async with Client(build_server()) as client:
            return (await client.list_tools()).tools, client.instructions

    tools, instructions = asyncio.run(go())
    assert {t.name for t in tools} == {
        "check_hmo_licence",
        "list_hmo_licences_in_postcode",
        "get_hmo_licence_details",
        "check_hmo_service_status",
    }
    for tool in tools:
        assert tool.annotations.read_only_hint is True
        assert "Use this" in tool.description
        assert tool.name in instructions
        assert all(p.get("description") for p in tool.input_schema["properties"].values())


def test_check_sends_the_key_and_a_tidy_postcode():
    result, sent = run("check_hmo_licence", {"postcode": " ox41aa ", "house": " 12 "}, answer=FOUND)
    assert (sent[0].method, str(sent[0].url)) == ("POST", "https://hmo.payapi.market/hmo-check")
    assert sent[0].headers["X-API-Key"] == KEY
    assert json.loads(sent[0].content) == {"postcode": "OX4 1AA", "house": "12"}
    assert result.structured_content["licensed"] is True
    assert result.structured_content["council_slug"] == "oxford"
    assert "address_matched" in result.structured_content["note"]


def test_no_record_is_not_reported_as_unlicensed():
    result, _ = run(*CHECK, answer={"licensed": False, "address_matched": None, "reason": "no_licences_in_postcode"})
    assert "does not prove" in result.structured_content["note"]
    result, _ = run("list_hmo_licences_in_postcode", {"postcode": "OX4 1AA"}, answer={"count": 0, "results": []})
    assert "does not prove" in result.structured_content["note"]


def days_from_now(days):
    return (datetime.now(UTC).date() + timedelta(days=days)).isoformat()


@pytest.mark.parametrize("licensed", [True, False])
def test_check_says_plainly_when_the_licence_has_expired(licensed):
    result, _ = run(*CHECK, answer={**FOUND, "licensed": licensed, "expiry_date": "2018-11-19"})
    found = result.structured_content
    assert found["note"].startswith("This licence has expired. It ended on 19 November 2018.")
    assert "address_matched" in found["note"] and "No record was found" not in found["note"]
    assert found["expiry_date"] == "2018-11-19"


@pytest.mark.parametrize(("expiry", "expired"), [(-1, True), (1, False), (None, False), ("not a date", False)])
def test_only_past_dates_count_as_expired(expiry, expired):
    value = days_from_now(expiry) if isinstance(expiry, int) else expiry
    for tool, args, answer in (
        (*CHECK, {**FOUND, "expiry_date": value}),
        ("get_hmo_licence_details", {"licence_number": "1", "council": "oxford"}, {**LICENCE, "expiry_date": value}),
    ):
        result, _ = run(tool, args, answer=answer)
        assert not result.is_error
        assert ("This licence has expired" in result.structured_content.get("note", "")) is expired


def test_list_marks_only_the_expired_licences():
    records = [{**LICENCE, "expiry_date": "2018-11-19"}, {**LICENCE, "expiry_date": days_from_now(30)}]
    result, _ = run("list_hmo_licences_in_postcode", {"postcode": "OX4 1AA"}, answer={"count": 2, "results": records})
    old, current = result.structured_content["results"]
    assert old["note"].startswith("This licence has expired.") and "note" not in current


def test_list_then_details_works_with_what_the_list_returned():
    listed, sent = run(
        "list_hmo_licences_in_postcode",
        {"postcode": "OX4 1AA"},
        answer={"postcode": "OX4 1AA", "council": "Oxford City Council", "count": 1, "results": [LICENCE]},
    )
    assert sent[0].url.path == "/hmo-by-postcode"
    found = listed.structured_content
    for council in (found["council"], found["council_slug"]):
        details, sent = run(
            "get_hmo_licence_details",
            {"licence_number": found["results"][0]["licence_number"], "council": council},
            answer={**LICENCE, "council": "Oxford City Council", "start_date": "2024-03-15"},
        )
        assert sent[0].url.path == "/hmo-licence-details"
        assert json.loads(sent[0].content) == {"licence_number": "24/00001/HMO", "council": "oxford"}
        assert details.structured_content["start_date"] == "2024-03-15"


def test_status_works_without_a_key_and_never_sends_one(monkeypatch):
    result, sent = run("check_hmo_service_status", answer={"status": "ok"})
    assert "X-API-Key" not in sent[0].headers and sent[0].url.path == "/health"
    monkeypatch.delenv("HMO_API_KEY")
    result, _ = run("check_hmo_service_status", answer={"status": "ok"})
    assert result.structured_content == {"status": "ok"}


@pytest.mark.parametrize("value", [None, "", "   "])
def test_missing_key_is_explained_and_nothing_is_sent(monkeypatch, value):
    monkeypatch.delenv("HMO_API_KEY") if value is None else monkeypatch.setenv("HMO_API_KEY", value)
    result, sent = run(*CHECK, answer=FOUND)
    assert result.is_error and "HMO_API_KEY" in text(result) and not sent


@pytest.mark.parametrize(
    ("tool", "args", "says"),
    [
        ("check_hmo_licence", {"postcode": "OX4", "house": "12"}, "whole postcode"),
        ("check_hmo_licence", {"postcode": "not a code", "house": "12"}, "whole postcode"),
        ("check_hmo_licence", {"postcode": "OX4 1AA", "house": " "}, "list_hmo_licences_in_postcode"),
        ("check_hmo_licence", {"postcode": "OX4 1AA"}, "house"),
        ("list_hmo_licences_in_postcode", {"postcode": ""}, "whole postcode"),
        ("get_hmo_licence_details", {"licence_number": "", "council": "oxford"}, "licence number"),
        ("get_hmo_licence_details", {"licence_number": "1", "council": " "}, "council"),
    ],
)
def test_bad_input_is_caught_before_using_quota(tool, args, says):
    result, sent = run(tool, args, answer=FOUND)
    assert result.is_error and says in text(result) and not sent


@pytest.mark.parametrize(
    ("status", "answer", "says"),
    [
        (401, {"error": "invalid_api_key", "detail": "API key not found."}, "did not accept the API key"),
        (401, {"error": "api_key_revoked", "detail": "x"}, "revoked"),
        (401, {"error": "trial_expired", "detail": "x"}, "expired"),
        (402, {"error": "quota_exceeded", "detail": "x", "resets_at": "2027-01-01T00:00:00+00:00"}, "resets on 2027-01-01"),
        (402, {"error": "Payment required", "accepts": []}, "did not recognise the API key"),
        (404, {"detail": {"error": "licence_not_found"}}, "No licence with that number"),
        (422, {"detail": [{"msg": "bad"}]}, "rejected the input"),
        (429, {"error": "rate_limited", "detail": "x"}, "Wait 60 seconds"),
        (500, {"error": "internal_error"}, "HTTP 500"),
        (502, "<html>Bad gateway</html>", "HTTP 502"),
        (302, "", "HTTP 302"),
        (200, "<html>not json</html>", "could not be read"),
        (200, ["unexpected"], "could not be read"),
    ],
)
def test_upstream_failures_are_explained_once_and_never_show_the_key(status, answer, says):
    result, sent = run(*CHECK, status=status, answer=answer)
    assert result.is_error and says in text(result)
    assert len(sent) == 1 and KEY not in text(result)


@pytest.mark.parametrize(
    ("fail", "says"),
    [(httpx2.ReadTimeout("slow"), "did not answer"), (httpx2.ConnectError("down"), "Could not reach")],
)
def test_network_failures_are_explained(fail, says):
    result, sent = run(*CHECK, fail=fail)
    assert result.is_error and says in text(result) and len(sent) == 1


def test_key_is_never_sent_over_plain_http(monkeypatch):
    monkeypatch.setenv("HMO_API_BASE_URL", "http://example.com")
    result, sent = run(*CHECK, answer=FOUND)
    assert result.is_error and "https://" in text(result) and not sent


def test_every_council_name_and_slug_is_understood():
    for slug, name in COUNCILS.items():
        assert slug_for(name) == slug_for(slug) == slug
    assert slug_for("Brighton and Hove") == "brighton"
    assert slug_for("Tower Hamlets") == "tower-hamlets"
    assert slug_for("Somewhere New Borough Council") == "somewhere-new"
