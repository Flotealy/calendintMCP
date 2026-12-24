"""Authentication, profile contact, API health, and changelog tools."""

from __future__ import annotations

import asyncio
import subprocess
import sys
from typing import Any

from mcp.server.mcpserver import MCPServer

from calendint_mcp.client import CalendintAPIError, CalendintClient


def register(mcp: MCPServer, client: CalendintClient) -> None:
    """Register auth, system, and changelog tools on the MCP server."""

    @mcp.tool()
    async def auth_status() -> dict[str, Any]:
        """Return current Calend'INT session status without exposing tokens or passwords."""
        await client.ensure_session()
        return client.status()

    @mcp.tool()
    async def auth_login(
        username: str,
        password: str,
        save_session: bool = True,
    ) -> dict[str, Any]:
        """Authenticate with Calend'INT using CAMPUS CAS credentials.

        When `save_session` is True, only the resulting JWT token (never the password)
        is saved to the local session file.
        """
        return await client.login(username, password, save_session=save_session)

    @mcp.tool()
    async def auth_set_token(
        token: str,
        save_session: bool = True,
    ) -> dict[str, Any]:
        """Authenticate using an existing Calend'INT JWT token (e.g. from browser localStorage)."""
        return await client.set_token(token, save_session=save_session)

    @mcp.tool()
    async def auth_login_window(timeout: int = 300) -> dict[str, Any]:
        """Open a local CAMPUS CAS login window so the user enters credentials privately.

        The password goes directly from the window to CAMPUS CAS and is never visible to
        the AI client. The resulting JWT is saved locally and loaded into this session.
        """
        cmd = [
            sys.executable,
            "-m",
            "calendint_mcp.login",
            "login",
            "--session",
            str(client.session_file),
            "--base-url",
            client.origin_url,
            "--timeout",
            str(timeout),
        ]

        def _run_window() -> subprocess.CompletedProcess[bytes]:
            return subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=timeout + 30,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=False,
            )

        try:
            proc = await asyncio.to_thread(_run_window)
        except subprocess.TimeoutExpired as exc:
            raise CalendintAPIError(408, "Login window timed out before completion.") from exc

        if proc.returncode != 0:
            detail = proc.stderr.decode(errors="replace").strip()[-500:] if proc.stderr else ""
            message = "Login window closed without completing authentication."
            if detail:
                message += f" ({detail})"
            raise CalendintAPIError(401, message)

        return await client.reload_session_file()

    @mcp.tool()
    async def auth_logout(clear_saved_session: bool = True) -> dict[str, Any]:
        """Log out of Calend'INT and revert to public (unauthenticated) mode."""
        return await client.logout(clear_saved_session=clear_saved_session)

    @mcp.tool()
    async def get_api_info() -> Any:
        """Fetch Calend'INT API root information (GET /api/)."""
        return await client.get("/", require_auth=False, skip_session=True)

    @mcp.tool()
    async def get_api_status() -> Any:
        """Check Calend'INT API health and migration status (GET /api/status)."""
        return await client.get("/status", require_auth=False, skip_session=True)

    @mcp.tool()
    async def get_me() -> Any:
        """Get the currently authenticated user's profile and stats (GET /api/auth/me)."""
        return await client.get("/auth/me", require_auth=True)

    @mcp.tool()
    async def update_my_contact(
        facebook_link: str | None = None,
        phone_number: str | None = None,
    ) -> Any:
        """Update the current user's contact links (PUT /api/auth/me, query params)."""
        return await client.put(
            "/auth/me",
            params={
                "facebook_link": facebook_link,
                "phone_number": phone_number,
            },
            require_auth=True,
        )

    @mcp.tool()
    async def list_changelogs() -> Any:
        """List Calend'INT changelogs visible to the current user (GET /api/changelogs)."""
        return await client.get("/changelogs", require_auth=True)

    @mcp.tool()
    async def list_unseen_changelogs() -> Any:
        """List unseen Calend'INT changelogs (GET /api/changelogs/unseen)."""
        return await client.get("/changelogs/unseen", require_auth=True)

    @mcp.tool()
    async def mark_changelog_seen(entry_id: str) -> Any:
        """Mark a changelog entry as seen (POST /api/changelogs/mark-seen/{entry_id})."""
        return await client.post(f"/changelogs/mark-seen/{entry_id}", require_auth=True)
