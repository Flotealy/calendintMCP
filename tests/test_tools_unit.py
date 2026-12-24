"""Unit tests verifying MCP tool registration and HTTP request mapping."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from mcp.server.mcpserver.exceptions import ToolError

from calendint_mcp.client import CalendintClient
from calendint_mcp.server import create_server


def _recording_client(tmp_path: Path) -> tuple[CalendintClient, list[dict[str, Any]]]:
    recorded: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body: Any = None
        if request.content:
            try:
                body = json.loads(request.content.decode("utf-8"))
            except ValueError:
                body = request.content.decode("utf-8", errors="replace")
        recorded.append(
            {
                "method": request.method,
                "path": request.url.path,
                "params": dict(request.url.params),
                "json": body,
                "auth": request.headers.get("authorization"),
            }
        )
        if request.url.path == "/api/auth/me":
            return httpx.Response(
                200,
                json={
                    "id": "u-1",
                    "email": "test@telecom-sudparis.eu",
                    "full_name": "Test User",
                    "is_superadmin": False,
                },
            )
        if request.url.path == "/api/status":
            return httpx.Response(200, json={"status": "ok", "last_migration": 33})
        if request.url.path == "/api/organizations/org-1/can-edit":
            return httpx.Response(200, json={"can_edit": False, "reason": "not_logged_in"})
        return httpx.Response(200, json={"ok": True, "path": request.url.path})

    client = CalendintClient(
        session_file=tmp_path / "session.json",
        transport=httpx.MockTransport(handler),
    )
    return client, recorded


async def test_all_tools_registered_without_duplicates(tmp_path: Path) -> None:
    client, _ = _recording_client(tmp_path)
    mcp, _ = create_server(client)
    try:
        tools = await mcp.list_tools()
        names = [t.name for t in tools]
        assert len(names) == len(set(names)), "Duplicate tool names detected"
        assert len(names) >= 120
        expected = {
            "auth_status",
            "auth_login",
            "auth_login_window",
            "auth_set_token",
            "auth_logout",
            "get_api_status",
            "list_events",
            "get_event",
            "create_event",
            "toggle_event_reaction",
            "list_organizations",
            "update_organization_member",
            "get_organization_groups",
            "toggle_tag_auto_approve",
            "subscribe_organization",
            "get_calendar_securekey",
            "get_event_payment_form",
            "list_user_links",
        }
        assert expected.issubset(set(names))
        # Destructive superadmin/credential-overwrite endpoints must stay excluded
        assert "sync_ldap_users" not in names
        assert "housekeeping" not in names
        assert "delete_user" not in names
        assert "set_helloasso_credentials" not in names
    finally:
        await client.aclose()


async def test_public_tools_work_anonymously_and_auth_tools_fail(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.delenv("CALENDINT_TOKEN", raising=False)
    monkeypatch.delenv("CALENDINT_USERNAME", raising=False)
    monkeypatch.delenv("CALENDINT_PASSWORD", raising=False)

    client, recorded = _recording_client(tmp_path)
    mcp, _ = create_server(client)
    try:
        await mcp.call_tool("get_api_status", {})
        await mcp.call_tool("list_events", {"page": 2, "size": 5, "search": "salsa"})
        await mcp.call_tool("get_event", {"event_id": "ev-1"})
        await mcp.call_tool("list_organizations", {})
        await mcp.call_tool("get_organization_events", {"org_id": "org-1"})
        await mcp.call_tool("get_organization_members", {"org_id": "org-1"})
        await mcp.call_tool("can_edit_organization", {"org_id": "org-1"})

        assert recorded[0]["path"] == "/api/status"
        assert recorded[0]["auth"] is None
        assert recorded[1]["path"] == "/api/events/"
        assert recorded[1]["params"] == {"page": "2", "size": "5", "search": "salsa"}
        assert recorded[1]["auth"] is None

        with pytest.raises(ToolError):
            await mcp.call_tool("get_me", {})
    finally:
        await client.aclose()


async def test_authenticated_tools_map_methods_query_params_and_bodies(tmp_path: Path) -> None:
    client, recorded = _recording_client(tmp_path)
    mcp, _ = create_server(client)
    try:
        await client.set_token("jwt-test", save_session=False)
        recorded.clear()

        await mcp.call_tool(
            "create_event",
            {
                "title": "Soirée Test",
                "start_time": "2026-12-30T19:00:00Z",
                "end_time": "2026-12-30T23:00:00Z",
                "organization_id": "org-1",
            },
        )
        assert recorded[-1]["method"] == "POST"
        assert recorded[-1]["path"] == "/api/events/"
        assert recorded[-1]["json"]["title"] == "Soirée Test"
        assert recorded[-1]["auth"] == "Bearer jwt-test"

        await mcp.call_tool("toggle_event_reaction", {"event_id": "ev-42", "emoji": "🔥"})
        assert recorded[-1]["method"] == "POST"
        assert recorded[-1]["path"] == "/api/events/ev-42/react"
        assert recorded[-1]["json"] == {"emoji": "🔥"}

        await mcp.call_tool(
            "update_organization_member",
            {
                "org_id": "org-1",
                "membership_id": "mem-1",
                "role": "org_admin",
                "title": "Président",
            },
        )
        assert recorded[-1]["method"] == "PUT"
        assert recorded[-1]["path"] == "/api/organizations/org-1/members/mem-1"
        assert recorded[-1]["params"] == {"role": "org_admin", "title": "Président"}
        assert recorded[-1]["json"] is None

        await mcp.call_tool("update_my_contact", {"phone_number": "0600000000"})
        assert recorded[-1]["method"] == "PUT"
        assert recorded[-1]["path"] == "/api/auth/me"
        assert recorded[-1]["params"] == {"phone_number": "0600000000"}

        await mcp.call_tool(
            "toggle_tag_auto_approve",
            {"tag_id": "tag-1", "is_auto_approved": True},
        )
        assert recorded[-1]["method"] == "PUT"
        assert recorded[-1]["path"] == "/api/tags/tag-1/auto-approve"
        assert recorded[-1]["params"] == {"is_auto_approved": "true"}

        await mcp.call_tool("subscribe_organization", {"org_id": "org-1"})
        assert recorded[-1]["method"] == "POST"
        assert recorded[-1]["path"] == "/api/subscriptions/organizations/org-1"

        await mcp.call_tool("get_calendar_securekey", {})
        assert recorded[-1]["method"] == "GET"
        assert recorded[-1]["path"] == "/api/calendar/securekey"

        await mcp.call_tool("get_event_payment_form", {"event_id": "ev-42"})
        assert recorded[-1]["method"] == "GET"
        assert recorded[-1]["path"] == "/api/helloasso/events/ev-42/payment-form"
    finally:
        await client.aclose()
