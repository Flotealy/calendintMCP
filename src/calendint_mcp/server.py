"""Calend'INT MCP server entrypoint."""

from __future__ import annotations

import argparse
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

from calendint_mcp.client import CalendintClient
from calendint_mcp.tools import (
    auth_system,
    events,
    groups_tags,
    helloasso,
    organizations,
    subscriptions_calendar,
    users,
)

INSTRUCTIONS = """\
MCP server for Calend'INT (https://cal.minet.net), the campus events and associations calendar.

Authentication modes:
- Works out of the box in **public (unauthenticated)** mode for reading public events,
  organizations, organization events/members/links, VAPID public key, and API status.
- For private/organization/group data and all write operations, authenticate using one of:
  1. `auth_login_window()` — opens a local CAMPUS CAS window so the user enters credentials
     privately (the password never reaches the AI client; only the JWT is saved locally).
  2. `calendint-mcp login` (or `calendint-mcp login --console`) in a terminal beforehand.
  3. `auth_login(username, password)` — authenticates via CAMPUS CAS directly.
  4. `auth_set_token(token)` — activates a Calend'INT JWT token (e.g. from browser localStorage).
  5. Environment variables / `.env`: `CALENDINT_TOKEN` or `CALENDINT_USERNAME` + `CALENDINT_PASSWORD`.

Use `auth_status()` to check the active mode (anonymous vs authenticated) without exposing secrets.
"""


def create_server(client: CalendintClient | None = None) -> tuple[MCPServer, CalendintClient]:
    """Create and configure the Calend'INT MCPServer with all tool modules registered."""
    api_client = client or CalendintClient()

    @asynccontextmanager
    async def lifespan(_server: MCPServer) -> AsyncIterator[None]:
        try:
            yield
        finally:
            await api_client.aclose()

    mcp = MCPServer(
        name="calendint-mcp",
        instructions=INSTRUCTIONS,
        version="0.1.0",
        lifespan=lifespan,
    )

    auth_system.register(mcp, api_client)
    events.register(mcp, api_client)
    organizations.register(mcp, api_client)
    groups_tags.register(mcp, api_client)
    subscriptions_calendar.register(mcp, api_client)
    users.register(mcp, api_client)
    helloasso.register(mcp, api_client)

    return mcp, api_client


def main(argv: list[str] | None = None) -> None:
    """CLI entrypoint for `calendint-mcp` (portable across any machine)."""
    # Load .env from the current working directory if present (never required).
    load_dotenv()

    raw_args = sys.argv[1:] if argv is None else list(argv)
    if raw_args and raw_args[0] in ("login", "logout", "status"):
        from calendint_mcp.login import main as login_main

        sys.exit(login_main(raw_args))

    parser = argparse.ArgumentParser(
        prog="calendint-mcp",
        description="Run the Calend'INT MCP server (or pass login/logout/status).",
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse", "streamable-http"],
        default="stdio",
        help="MCP transport to use (default: stdio).",
    )
    args = parser.parse_args(raw_args)

    mcp, _ = create_server()
    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()
