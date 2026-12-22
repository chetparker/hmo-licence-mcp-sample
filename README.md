# HMO licence checks for AI agents

This lets an AI assistant such as Claude or Cursor check whether a UK property is on a council's register of licensed HMOs (Houses in Multiple Occupation).

It is an MCP server. MCP is the standard way to give an AI assistant extra tools. Once it is set up you can ask things like:

- "Is 12 at this postcode a licensed HMO? When does the licence expire?"
- "List the licensed HMOs in this postcode and tell me which expire next year."
- "Get the full record for that licence."

Built by [PayAPI Market](https://www.payapi.market). We also [build MCP servers for other companies' APIs](https://payapi.market/mcp-build).

## What it can do

| Tool | What it does |
|---|---|
| `check_hmo_licence` | Checks one property, by postcode and house number |
| `list_hmo_licences_in_postcode` | Lists every HMO licence on record at a postcode, marking expired ones |
| `get_hmo_licence_details` | Gets the full record for one licence |
| `check_hmo_service_status` | Says whether the service is running |

It only reads information. It cannot change anything.

**Please note:** not every council is covered. "No record found" does not prove a property has no licence. The records are copies of council registers and some are old. When a licence is past its expiry date, the answer says "This licence has expired". Ask the council if you need to be certain.

## Before you start

You need two things.

1. **An API key** for the HMO Licence API. Keys are issued by hand. Ask through [payapi.market](https://www.payapi.market).
2. **uv**, a free program that runs this one. [Install uv](https://docs.astral.sh/uv/getting-started/installation/).

Then open a terminal and run these lines one at a time:

```bash
git clone https://github.com/chetparker/hmo-licence-mcp-sample.git
cd hmo-licence-mcp-sample
cp .env.example .env
uv sync
pwd
```

The last line prints the folder's full path. Keep it, because the steps below need it where they say `/full/path/to/hmo-licence-mcp-sample`.

Now open the new `.env` file in a text editor and paste your key after `HMO_API_KEY=`. Files that start with a dot can be hidden: on a Mac, press Cmd, Shift and the full stop key in Finder to see them. Your key stays in this one file on your computer.

## Set it up in Claude Desktop

1. In Claude Desktop, open **Settings**, then **Developer**, then **Edit Config**.
2. Add this to the file, with your own path. If the file already has an `mcpServers` section, add only the `hmo-licences` part to it.

```json
{
  "mcpServers": {
    "hmo-licences": {
      "command": "uv",
      "args": ["--directory", "/full/path/to/hmo-licence-mcp-sample", "run", "--env-file", ".env", "hmo-mcp-sample"]
    }
  }
}
```

3. Quit Claude Desktop fully and open it again.

If Claude says it cannot find `uv`, run `which uv` in the terminal (`where uv` on Windows) and use the full path it prints instead of `"uv"`. On Windows, write paths with double backslashes, such as `C:\\Users\\you\\hmo-licence-mcp-sample`.

## Set it up in Claude Code

Run this, with your own path:

```bash
claude mcp add --scope user hmo-licences -- uv --directory /full/path/to/hmo-licence-mcp-sample run --env-file .env hmo-mcp-sample
```

Then type `/mcp` inside Claude Code to see it connected.

## Set it up in Cursor

Open the file `.cursor/mcp.json` in your home folder, or create it, and add the same block shown for Claude Desktop. Then check it is switched on in Cursor's MCP settings.

## If something goes wrong

| What you see | What to do |
|---|---|
| "The HMO_API_KEY setting is missing" | Add your key to `.env`, then restart the app |
| "did not accept the API key" | Copy the key again, with no spaces or missing letters |
| "used all its calls for this month" | Wait for the reset date, or ask for a bigger allowance |
| "not a full UK postcode" | Use the whole postcode, such as OX4 1AA, not just OX4 |
| The tools do not appear | Check the path in your settings, then quit and reopen the app |

## Run the tests

```bash
uv run pytest
```

These use a pretend version of the API, so they need no key and use none of your allowance.

To try every tool on the real API, with your key in `.env`:

```bash
uv run --env-file .env python scripts/live_check.py "OX4 1AA"
```

Use a postcode where you know there is a licensed HMO. This uses up to 3 calls of your allowance and writes the answers to [TEST-RESULTS.md](TEST-RESULTS.md), with the key, addresses and names removed and the postcode replaced by a label.

## Put it on the web

You only need this if several people should share one server. It runs anywhere that takes a Dockerfile. The repo includes settings for Railway (`railway.json`).

1. Create a new Railway project from your copy of this repo.
2. Add two variables:
   - `HMO_API_KEY`: your API key
   - `MCP_ACCESS_TOKEN`: a long random password you make up. `openssl rand -hex 32` makes a good one.
3. Deploy, then create a public domain in the service's networking settings.

Your server's address is that domain followed by `/mcp`. To connect Claude Code to it:

```bash
claude mcp add --transport http hmo-licences https://your-domain.example/mcp --header "Authorization: Bearer YOUR_MCP_ACCESS_TOKEN"
```

In Cursor, use this block instead:

```json
{
  "mcpServers": {
    "hmo-licences": {
      "url": "https://your-domain.example/mcp",
      "headers": { "Authorization": "Bearer YOUR_MCP_ACCESS_TOKEN" }
    }
  }
}
```

Give the access token only to people you trust: anyone who has it can use up your API allowance. The server will not start on the web without one. In Claude Desktop, use the local setup above.

To try the web version on your own computer with Docker, fill in both lines of `.env`, then run:

```bash
docker build -t hmo-mcp-sample .
docker run --rm -p 8000:8000 --env-file .env hmo-mcp-sample
```

## Licence

MIT. See [LICENSE](LICENSE).
