"""Read-only live integration tests against https://cal.minet.net/api."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from calendint_mcp.client import CalendintAPIError, CalendintClient


async def test_live_public_read_only(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("CALENDINT_TOKEN", raising=False)
    monkeypatch.delenv("CALENDINT_USERNAME", raising=False)
    monkeypatch.delenv("CALENDINT_PASSWORD", raising=False)

    client = CalendintClient(session_file=tmp_path / "no_session.json")
    try:
        status = await client.get("/status", skip_session=True)
        assert status.get("status") == "ok"

        events = await client.get("/events/", params={"size": 3}, require_auth=False)
        assert "items" in events
        assert isinstance(events["items"], list)

        orgs = await client.get("/organizations/", require_auth=False)
        assert isinstance(orgs, list)
        assert len(orgs) > 0

        org_id = orgs[0]["id"]
        can_edit = await client.get(f"/organizations/{org_id}/can-edit", require_auth=False)
        assert can_edit.get("can_edit") is False

        with pytest.raises(CalendintAPIError) as exc_info:
            await client.get("/auth/me", require_auth=True)
        assert exc_info.value.status_code == 401
    finally:
        await client.aclose()


@pytest.mark.skipif(
    not (
        os.environ.get("CALENDINT_TOKEN")
        or (os.environ.get("CALENDINT_USERNAME") and os.environ.get("CALENDINT_PASSWORD"))
        or Path(".calendint_session.json").is_file()
    ),
    reason="No Calend'INT credentials or saved local session configured.",
)
async def test_live_authenticated_read_only() -> None:
    client = CalendintClient()
    try:
        me = await client.get("/auth/me", require_auth=True)
        assert "id" in me
        assert "email" in me
    finally:
        await client.aclose()
