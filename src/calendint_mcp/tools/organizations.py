"""Organization, membership, links, and images MCP tools."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from calendint_mcp.client import CalendintClient


def register(mcp: MCPServer, client: CalendintClient) -> None:
    """Register organization tools on the MCP server."""

    # Public + Auth endpoints (automatically include bearer token when authenticated)

    @mcp.tool()
    async def list_organizations() -> Any:
        """List all organizations (GET /api/organizations/). Works publicly."""
        return await client.get("/organizations/", require_auth=False)

    @mcp.tool()
    async def get_organization(org_id: str) -> Any:
        """Get organization details (GET /api/organizations/{org_id}). Works publicly."""
        return await client.get(f"/organizations/{org_id}", require_auth=False)

    @mcp.tool()
    async def get_organization_events(org_id: str) -> Any:
        """List events for an organization (GET /api/organizations/{org_id}/events)."""
        return await client.get(f"/organizations/{org_id}/events", require_auth=False)

    @mcp.tool()
    async def get_organization_members(org_id: str) -> Any:
        """List members of an organization (GET /api/organizations/{org_id}/members)."""
        return await client.get(f"/organizations/{org_id}/members", require_auth=False)

    @mcp.tool()
    async def get_organization_links(org_id: str) -> Any:
        """List links of an organization (GET /api/organizations/{org_id}/links)."""
        return await client.get(f"/organizations/{org_id}/links", require_auth=False)

    @mcp.tool()
    async def can_edit_organization(org_id: str) -> Any:
        """Check whether the current session can edit an organization (GET /api/organizations/{org_id}/can-edit)."""
        return await client.get(f"/organizations/{org_id}/can-edit", require_auth=False)

    # Authenticated endpoints

    @mcp.tool()
    async def create_organization(
        name: str,
        slug: str,
        type: str,
        description: str | None = None,
        color_primary: str | None = None,
        color_secondary: str | None = None,
        color_dark: str | None = None,
        parent_id: str | None = None,
        delete_after: str | None = None,
        logo_file_id: str | None = None,
    ) -> Any:
        """Create an organization (POST /api/organizations/).

        `type` must be one of: association, club, liste, administration, gate.
        """
        payload: dict[str, Any] = {"name": name, "slug": slug, "type": type}
        for key, value in (
            ("description", description),
            ("color_primary", color_primary),
            ("color_secondary", color_secondary),
            ("color_dark", color_dark),
            ("parent_id", parent_id),
            ("delete_after", delete_after),
            ("logo_file_id", logo_file_id),
        ):
            if value is not None:
                payload[key] = value
        return await client.post("/organizations/", json=payload, require_auth=True)

    @mcp.tool()
    async def update_organization(
        org_id: str,
        name: str,
        slug: str,
        type: str,
        description: str | None = None,
        color_primary: str | None = None,
        color_secondary: str | None = None,
        color_dark: str | None = None,
        parent_id: str | None = None,
        delete_after: str | None = None,
        logo_file_id: str | None = None,
        hide_members_from_year_1: bool | None = None,
        hide_members_from_year_2: bool | None = None,
        hide_members_from_year_3: bool | None = None,
    ) -> Any:
        """Update an organization (PUT /api/organizations/{org_id})."""
        payload: dict[str, Any] = {"name": name, "slug": slug, "type": type}
        for key, value in (
            ("description", description),
            ("color_primary", color_primary),
            ("color_secondary", color_secondary),
            ("color_dark", color_dark),
            ("parent_id", parent_id),
            ("delete_after", delete_after),
            ("logo_file_id", logo_file_id),
            ("hide_members_from_year_1", hide_members_from_year_1),
            ("hide_members_from_year_2", hide_members_from_year_2),
            ("hide_members_from_year_3", hide_members_from_year_3),
        ):
            if value is not None:
                payload[key] = value
        return await client.put(f"/organizations/{org_id}", json=payload, require_auth=True)

    @mcp.tool()
    async def delete_organization(org_id: str) -> Any:
        """Delete an organization (DELETE /api/organizations/{org_id})."""
        return await client.delete(f"/organizations/{org_id}", require_auth=True)

    @mcp.tool()
    async def add_organization_member(
        org_id: str,
        email: str,
        role: str,
        title: str | None = None,
    ) -> Any:
        """Add a member to an organization (POST /api/organizations/{org_id}/members).

        `role` must be one of: org_admin, org_member, org_viewer.
        """
        payload: dict[str, Any] = {"email": email, "role": role}
        if title is not None:
            payload["title"] = title
        return await client.post(
            f"/organizations/{org_id}/members",
            json=payload,
            require_auth=True,
        )

    @mcp.tool()
    async def update_organization_member(
        org_id: str,
        membership_id: str,
        role: str | None = None,
        title: str | None = None,
        can_manage_payment_forms: bool | None = None,
    ) -> Any:
        """Update an organization member's role/title (PUT /api/organizations/{org_id}/members/{membership_id}, query params)."""
        return await client.put(
            f"/organizations/{org_id}/members/{membership_id}",
            params={
                "role": role,
                "title": title,
                "can_manage_payment_forms": can_manage_payment_forms,
            },
            require_auth=True,
        )

    @mcp.tool()
    async def remove_organization_member(org_id: str, membership_id: str) -> Any:
        """Remove a member from an organization (DELETE /api/organizations/{org_id}/members/{membership_id})."""
        return await client.delete(
            f"/organizations/{org_id}/members/{membership_id}",
            require_auth=True,
        )

    @mcp.tool()
    async def reorder_organization_members(
        org_id: str,
        membership_ids: list[str],
    ) -> Any:
        """Reorder organization members (POST /api/organizations/{org_id}/members/reorder)."""
        return await client.post(
            f"/organizations/{org_id}/members/reorder",
            json={"membership_ids": membership_ids},
            require_auth=True,
        )

    @mcp.tool()
    async def get_organization_member_visibility(org_id: str) -> Any:
        """Get member visibility settings (GET /api/organizations/{org_id}/member-visibility)."""
        return await client.get(
            f"/organizations/{org_id}/member-visibility",
            require_auth=True,
        )

    @mcp.tool()
    async def update_organization_member_visibility(
        org_id: str,
        hidden_from_years: list[int],
    ) -> Any:
        """Update organization member visibility settings (PUT /api/organizations/{org_id}/member-visibility)."""
        return await client.put(
            f"/organizations/{org_id}/member-visibility",
            json={"hidden_from_years": hidden_from_years},
            require_auth=True,
        )

    @mcp.tool()
    async def update_membership_visibility(
        org_id: str,
        membership_id: str,
        hidden_from_years: list[int],
    ) -> Any:
        """Update visibility settings for a single membership (PUT /api/organizations/{org_id}/members/{membership_id}/visibility)."""
        return await client.put(
            f"/organizations/{org_id}/members/{membership_id}/visibility",
            json={"hidden_from_years": hidden_from_years},
            require_auth=True,
        )

    @mcp.tool()
    async def transfer_membership(
        org_id: str,
        membership_id: str,
        successors: list[dict[str, Any]],
    ) -> Any:
        """Transfer an organization membership to successor(s) (POST /api/organizations/{org_id}/members/{membership_id}/transfer)."""
        return await client.post(
            f"/organizations/{org_id}/members/{membership_id}/transfer",
            json={"successors": successors},
            require_auth=True,
        )

    @mcp.tool()
    async def request_membership_transfer(org_id: str, membership_id: str) -> Any:
        """Request a membership transfer email/workflow (POST /api/organizations/{org_id}/members/{membership_id}/request-transfer)."""
        return await client.post(
            f"/organizations/{org_id}/members/{membership_id}/request-transfer",
            require_auth=True,
        )

    @mcp.tool()
    async def create_organization_link(
        org_id: str,
        name: str,
        url: str,
        order: int = 0,
    ) -> Any:
        """Create a link on an organization page (POST /api/organizations/{org_id}/links)."""
        return await client.post(
            f"/organizations/{org_id}/links",
            json={"name": name, "url": url, "order": order},
            require_auth=True,
        )

    @mcp.tool()
    async def update_organization_link(
        link_id: str,
        name: str | None = None,
        url: str | None = None,
        order: int | None = None,
    ) -> Any:
        """Update an organization link (PUT /api/organization-links/{link_id})."""
        payload = {
            key: value
            for key, value in {"name": name, "url": url, "order": order}.items()
            if value is not None
        }
        return await client.put(f"/organization-links/{link_id}", json=payload, require_auth=True)

    @mcp.tool()
    async def delete_organization_link(link_id: str) -> Any:
        """Delete an organization link (DELETE /api/organization-links/{link_id})."""
        return await client.delete(f"/organization-links/{link_id}", require_auth=True)

    @mcp.tool()
    async def list_organization_images(org_id: str) -> Any:
        """List stored images for an organization (GET /api/organizations/{org_id}/images)."""
        return await client.get(f"/organizations/{org_id}/images", require_auth=True)

    @mcp.tool()
    async def upload_organization_image(org_id: str, file_path: str) -> Any:
        """Upload a local image file to an organization (POST /api/organizations/{org_id}/images)."""
        return await client.upload_local_file(
            f"/organizations/{org_id}/images",
            file_path,
            field_name="file",
            require_auth=True,
        )

    @mcp.tool()
    async def delete_organization_image(org_id: str, image_id: str) -> Any:
        """Delete an organization image (DELETE /api/organizations/{org_id}/images/{image_id})."""
        return await client.delete(
            f"/organizations/{org_id}/images/{image_id}",
            require_auth=True,
        )
