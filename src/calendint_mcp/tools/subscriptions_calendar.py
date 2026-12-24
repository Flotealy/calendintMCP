"""Subscriptions, ICS calendar export, short links, uploads, and VAPID tools."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from calendint_mcp.client import CalendintClient


def register(mcp: MCPServer, client: CalendintClient) -> None:
    """Register subscriptions, calendar, short-link, upload, and notification tools."""

    # Subscriptions (all require auth)

    @mcp.tool()
    async def get_my_subscriptions() -> Any:
        """List the current user's subscriptions (GET /api/subscriptions/me)."""
        return await client.get("/subscriptions/me", require_auth=True)

    @mcp.tool()
    async def subscribe_organization(org_id: str) -> Any:
        """Subscribe to an organization's events (POST /api/subscriptions/organizations/{org_id})."""
        return await client.post(
            f"/subscriptions/organizations/{org_id}",
            require_auth=True,
        )

    @mcp.tool()
    async def unsubscribe_organization(org_id: str) -> Any:
        """Unsubscribe from an organization (DELETE /api/subscriptions/organizations/{org_id})."""
        return await client.delete(
            f"/subscriptions/organizations/{org_id}",
            require_auth=True,
        )

    @mcp.tool()
    async def subscribe_tag(tag_id: str) -> Any:
        """Subscribe to a tag (POST /api/subscriptions/tags/{tag_id})."""
        return await client.post(f"/subscriptions/tags/{tag_id}", require_auth=True)

    @mcp.tool()
    async def unsubscribe_tag(tag_id: str) -> Any:
        """Unsubscribe from a tag (DELETE /api/subscriptions/tags/{tag_id})."""
        return await client.delete(f"/subscriptions/tags/{tag_id}", require_auth=True)

    @mcp.tool()
    async def subscribe_all() -> Any:
        """Subscribe to all public events (POST /api/subscriptions/all)."""
        return await client.post("/subscriptions/all", require_auth=True)

    @mcp.tool()
    async def unsubscribe_all() -> Any:
        """Unsubscribe from all events (DELETE /api/subscriptions/all)."""
        return await client.delete("/subscriptions/all", require_auth=True)

    # Calendar export

    @mcp.tool()
    async def get_calendar_securekey() -> Any:
        """Get the current user's private ICS calendar securekey (GET /api/calendar/securekey)."""
        return await client.get("/calendar/securekey", require_auth=True)

    @mcp.tool()
    async def export_user_calendar_ics(securekey: str, user_id: str) -> Any:
        """Fetch a user's ICS calendar feed using their securekey (GET /api/calendar/{securekey}/{user_id}.ics)."""
        return await client.get(
            f"/calendar/{securekey}/{user_id}.ics",
            require_auth=False,
        )

    # Short links

    @mcp.tool()
    async def create_short_link(item_type: str, item_id: str, action_type: str) -> Any:
        """Create a short link (POST /api/short-links/)."""
        return await client.post(
            "/short-links/",
            json={
                "item_type": item_type,
                "item_id": item_id,
                "action_type": action_type,
            },
            require_auth=True,
        )

    @mcp.tool()
    async def visit_short_link(short_id: str) -> Any:
        """Resolve/visit a short link (GET /api/short-links/visit/{short_id}). Works publicly."""
        return await client.get(f"/short-links/visit/{short_id}", require_auth=False)

    @mcp.tool()
    async def get_short_link_info(short_id: str) -> Any:
        """Get metadata for a short link (GET /api/short-links/info/{short_id})."""
        return await client.get(f"/short-links/info/{short_id}", require_auth=True)

    @mcp.tool()
    async def confirm_short_link(short_id: str) -> Any:
        """Confirm a short-link subscription action (POST /api/short-links/confirm/{short_id})."""
        return await client.post(f"/short-links/confirm/{short_id}", require_auth=True)

    # Uploads (all require auth)

    @mcp.tool()
    async def upload_image(file_path: str) -> Any:
        """Upload a local image file (POST /api/upload/image)."""
        return await client.upload_local_file(
            "/upload/image",
            file_path,
            field_name="file",
            require_auth=True,
        )

    @mcp.tool()
    async def delete_image(filename: str) -> Any:
        """Delete an uploaded image by filename (DELETE /api/upload/image, query param)."""
        return await client.delete(
            "/upload/image",
            params={"filename": filename},
            require_auth=True,
        )

    @mcp.tool()
    async def upload_video(file_path: str) -> Any:
        """Upload a local video file (POST /api/upload/video)."""
        return await client.upload_local_file(
            "/upload/video",
            file_path,
            field_name="file",
            require_auth=True,
        )

    # Notifications (public VAPID key)

    @mcp.tool()
    async def get_vapid_public_key() -> Any:
        """Get the Web Push VAPID public key (GET /api/notifications/vapid-public-key)."""
        return await client.get("/notifications/vapid-public-key", require_auth=False)
