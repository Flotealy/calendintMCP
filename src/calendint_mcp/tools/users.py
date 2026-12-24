"""User profile, memberships, links, and directory search MCP tools."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from calendint_mcp.client import CalendintClient


def register(mcp: MCPServer, client: CalendintClient) -> None:
    """Register user tools on the MCP server."""

    @mcp.tool()
    async def list_user_links(user_id: str) -> Any:
        """List public links of a user (GET /api/users/{user_id}/links). Works publicly."""
        return await client.get(f"/users/{user_id}/links", require_auth=False)

    @mcp.tool()
    async def get_my_organizations() -> Any:
        """List organizations the current user belongs to (GET /api/users/me/organizations)."""
        return await client.get("/users/me/organizations", require_auth=True)

    @mcp.tool()
    async def get_my_memberships() -> Any:
        """List the current user's organization memberships (GET /api/users/me/memberships)."""
        return await client.get("/users/me/memberships", require_auth=True)

    @mcp.tool()
    async def get_my_groups() -> Any:
        """List groups the current user belongs to (GET /api/users/me/groups)."""
        return await client.get("/users/me/groups", require_auth=True)

    @mcp.tool()
    async def update_my_profile(
        full_name: str | None = None,
        profile_picture_file_id: str | None = None,
        phone_number: str | None = None,
    ) -> Any:
        """Update the current user's profile (PUT /api/users/me)."""
        payload = {
            key: value
            for key, value in {
                "full_name": full_name,
                "profile_picture_file_id": profile_picture_file_id,
                "phone_number": phone_number,
            }.items()
            if value is not None
        }
        return await client.put("/users/me", json=payload, require_auth=True)

    @mcp.tool()
    async def list_my_links() -> Any:
        """List the current user's profile links (GET /api/users/me/links)."""
        return await client.get("/users/me/links", require_auth=True)

    @mcp.tool()
    async def create_my_link(name: str, url: str, order: int = 0) -> Any:
        """Create a personal profile link (POST /api/users/me/links)."""
        return await client.post(
            "/users/me/links",
            json={"name": name, "url": url, "order": order},
            require_auth=True,
        )

    @mcp.tool()
    async def update_my_link(
        link_id: str,
        name: str,
        url: str,
        order: int = 0,
    ) -> Any:
        """Update one of the current user's profile links (PUT /api/users/me/links/{link_id})."""
        return await client.put(
            f"/users/me/links/{link_id}",
            json={"name": name, "url": url, "order": order},
            require_auth=True,
        )

    @mcp.tool()
    async def delete_my_link(link_id: str) -> Any:
        """Delete one of the current user's profile links (DELETE /api/users/me/links/{link_id})."""
        return await client.delete(f"/users/me/links/{link_id}", require_auth=True)

    @mcp.tool()
    async def get_user_profile(user_id: str) -> Any:
        """Get another user's profile (GET /api/users/{user_id})."""
        return await client.get(f"/users/{user_id}", require_auth=True)

    @mcp.tool()
    async def get_user_memberships(user_id: str) -> Any:
        """Get another user's organization memberships (GET /api/users/{user_id}/memberships)."""
        return await client.get(f"/users/{user_id}/memberships", require_auth=True)

    @mcp.tool()
    async def search_users(q: str) -> Any:
        """Search users by name or email (GET /api/users/search)."""
        return await client.get("/users/search", params={"q": q}, require_auth=True)

    @mcp.tool()
    async def list_users(
        page: int = 1,
        size: int = 20,
        search: str | None = None,
    ) -> Any:
        """List users (admin/authenticated endpoint, GET /api/users/)."""
        return await client.get(
            "/users/",
            params={"page": page, "size": size, "search": search},
            require_auth=True,
        )

    @mcp.tool()
    async def invite_user(email: str) -> Any:
        """Invite a user by email (POST /api/users/invite)."""
        return await client.post("/users/invite", json={"email": email}, require_auth=True)
