"""Organization groups and tags management MCP tools (all require auth)."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from calendint_mcp.client import CalendintClient


def register(mcp: MCPServer, client: CalendintClient) -> None:
    """Register group and tag tools on the MCP server."""

    # Groups

    @mcp.tool()
    async def get_organization_groups(org_id: str) -> Any:
        """List groups belonging to an organization (GET /api/organizations/{org_id}/groups)."""
        return await client.get(f"/organizations/{org_id}/groups", require_auth=True)

    @mcp.tool()
    async def create_group(
        org_id: str,
        name: str,
        description: str | None = None,
    ) -> Any:
        """Create a group inside an organization (POST /api/organizations/{org_id}/groups)."""
        payload: dict[str, Any] = {"name": name}
        if description is not None:
            payload["description"] = description
        return await client.post(
            f"/organizations/{org_id}/groups",
            json=payload,
            require_auth=True,
        )

    @mcp.tool()
    async def update_group(
        group_id: str,
        name: str | None = None,
        description: str | None = None,
    ) -> Any:
        """Update a group (PUT /api/groups/{group_id})."""
        payload = {
            key: value
            for key, value in {"name": name, "description": description}.items()
            if value is not None
        }
        return await client.put(f"/groups/{group_id}", json=payload, require_auth=True)

    @mcp.tool()
    async def delete_group(group_id: str) -> Any:
        """Delete a group (DELETE /api/groups/{group_id})."""
        return await client.delete(f"/groups/{group_id}", require_auth=True)

    @mcp.tool()
    async def get_group_members(group_id: str) -> Any:
        """List members of a group (GET /api/groups/{group_id}/members)."""
        return await client.get(f"/groups/{group_id}/members", require_auth=True)

    @mcp.tool()
    async def add_group_member(group_id: str, user_email: str) -> Any:
        """Add a member to a group by email (POST /api/groups/{group_id}/members)."""
        return await client.post(
            f"/groups/{group_id}/members",
            json={"user_email": user_email},
            require_auth=True,
        )

    @mcp.tool()
    async def leave_group(group_id: str) -> Any:
        """Remove the current user from a group (DELETE /api/groups/{group_id}/members/me)."""
        return await client.delete(f"/groups/{group_id}/members/me", require_auth=True)

    @mcp.tool()
    async def remove_group_member(group_id: str, user_id: str) -> Any:
        """Remove a specific user from a group (DELETE /api/groups/{group_id}/members/{user_id})."""
        return await client.delete(
            f"/groups/{group_id}/members/{user_id}",
            require_auth=True,
        )

    # Tags

    @mcp.tool()
    async def get_organization_tags(org_id: str) -> Any:
        """List tags belonging to an organization (GET /api/organizations/{org_id}/tags)."""
        return await client.get(f"/organizations/{org_id}/tags", require_auth=True)

    @mcp.tool()
    async def create_tag(org_id: str, name: str, color: str) -> Any:
        """Create a tag for an organization (POST /api/organizations/{org_id}/tags)."""
        return await client.post(
            f"/organizations/{org_id}/tags",
            json={"name": name, "color": color},
            require_auth=True,
        )

    @mcp.tool()
    async def update_tag(
        tag_id: str,
        name: str | None = None,
        color: str | None = None,
    ) -> Any:
        """Update a tag (PUT /api/tags/{tag_id})."""
        payload = {
            key: value
            for key, value in {"name": name, "color": color}.items()
            if value is not None
        }
        return await client.put(f"/tags/{tag_id}", json=payload, require_auth=True)

    @mcp.tool()
    async def delete_tag(tag_id: str) -> Any:
        """Delete a tag (DELETE /api/tags/{tag_id})."""
        return await client.delete(f"/tags/{tag_id}", require_auth=True)

    @mcp.tool()
    async def toggle_tag_auto_approve(tag_id: str, is_auto_approved: bool) -> Any:
        """Toggle auto-approval for a tag (PUT /api/tags/{tag_id}/auto-approve, query param)."""
        return await client.put(
            f"/tags/{tag_id}/auto-approve",
            params={"is_auto_approved": is_auto_approved},
            require_auth=True,
        )
