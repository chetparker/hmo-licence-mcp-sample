"""Start the real program both ways, against a fake HMO API on this computer."""

import asyncio
import json
import os
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler
from socketserver import ThreadingTCPServer

import httpx2
import pytest
from mcp import Client, StdioServerParameters
from mcp.client.streamable_http import streamable_http_client

TOKEN = "test-access-token-0123456789"
ARGS = ("check_hmo_licence", {"postcode": "OX4 1AA", "house": "12"})


@pytest.fixture
def env():
    class FakeApi(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            good = self.headers.get("X-API-Key") == "test-key-not-real"
            body = {"licensed": True, "council": "Oxford City Council"} if good else {"error": "invalid_api_key"}
            self.send_response(200 if good else 401)
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def log_message(self, *args):
            pass

    # Not HTTPServer: that looks up this computer's name, which can take 30 seconds on a Mac.
    api = ThreadingTCPServer(("127.0.0.1", 0), FakeApi)
    threading.Thread(target=api.serve_forever, daemon=True).start()
    yield {
        "PATH": os.environ["PATH"],
        "HMO_API_KEY": "test-key-not-real",
        "HMO_API_BASE_URL": f"http://127.0.0.1:{api.server_address[1]}",
    }
    api.shutdown()
    api.server_close()


async def use(target):
    async with Client(target) as client:
        tools = (await client.list_tools()).tools
        return tools, await client.call_tool(*ARGS)


def test_runs_on_this_computer_over_stdio(env):
    command = StdioServerParameters(command=sys.executable, args=["-m", "hmo_mcp.server"], env=env)
    tools, result = asyncio.run(use(command))
    assert len(tools) == 4 and result.structured_content["council_slug"] == "oxford"


def test_runs_as_a_web_server_and_needs_the_token(env):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    server = subprocess.Popen(
        [sys.executable, "-m", "hmo_mcp.server", "--http"],
        env={**env, "MCP_ACCESS_TOKEN": TOKEN, "PORT": str(port)},
    )
    try:
        for _ in range(100):
            try:
                if httpx2.get(f"{base}/health").status_code == 200:
                    break
            except httpx2.HTTPError:
                time.sleep(0.1)
        assert httpx2.post(f"{base}/mcp", json={}).status_code == 401
        assert httpx2.post(f"{base}/mcp", json={}, headers={"Authorization": "Bearer wrong"}).status_code == 401

        async def go():
            headers = {"Authorization": f"Bearer {TOKEN}"}
            async with httpx2.AsyncClient(headers=headers) as http:
                return await use(streamable_http_client(f"{base}/mcp", http_client=http))

        tools, result = asyncio.run(go())
        assert len(tools) == 4 and result.structured_content["licensed"] is True

        # A page in someone's browser must not be able to use it, even with the token.
        headers = {"Authorization": f"Bearer {TOKEN}", "Origin": "https://evil.example"}
        assert httpx2.post(f"{base}/mcp", json={}, headers=headers).status_code == 403
    finally:
        server.terminate()
        server.wait(10)


@pytest.mark.parametrize("token", ["", "short"])
def test_web_server_will_not_start_without_a_proper_token(env, token):
    done = subprocess.run(
        [sys.executable, "-m", "hmo_mcp.server", "--http"],
        env={**env, "MCP_ACCESS_TOKEN": token},
        check=False,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert done.returncode != 0 and "MCP_ACCESS_TOKEN" in done.stderr
