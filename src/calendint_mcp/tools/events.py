"""Event listing, creation, moderation, export, and reaction tools."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from calendint_mcp.client import CalendintClient


def register(mcp: MCPServer, client: CalendintClient) -> None:
    """Register event tools on the MCP server."""

    @mcp.tool()
    async def list_events(
        page: int = 1,
        size: int = 20,
        upcoming: bool | None = None,
        search: str | None = None,
        organization_id: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        featured: bool | None = None,
    ) -> Any:
        """List events (GET /api/events/).

        Works in public (unauthenticated) mode for public events, and automatically
        includes authenticated visibility (org/group/private events) when logged in.
        """
        return await client.get(
            "/events/",
            params={
                "page": page,
                "size": size,
                "upcoming": upcoming,
                "search": search,
                "organization_id": organization_id,
                "start_date": start_date,
                "end_date": end_date,
                "featured": featured,
            },
            require_auth=False,
        )

    @mcp.tool()
    async def get_event(event_id: str) -> Any:
        """Get details for a single event (GET /api/events/{event_id}).

        Works publicly for public events and uses auth token when logged in.
        """
        return await client.get(f"/events/{event_id}", require_auth=False)

    @mcp.tool()
    async def create_event(
        title: str,
        start_time: str,
        end_time: str,
        organization_id: str,
        description: str | None = None,
        location: str | None = None,
        location_url: str | None = None,
        visibility: str = "public_pending",
        group_id: str | None = None,
        tag_ids: list[str] | None = None,
        guest_organization_ids: list[str] | None = None,
        hide_details: bool = False,
        poster_file_id: str | None = None,
        video_file_id: str | None = None,
        links: list[dict[str, str]] | None = None,
    ) -> Any:
        """Create a new event (POST /api/events/). Requires authentication.

        `start_time` and `end_time` must be ISO-8601 datetime strings.
        Each item in `links` should be `{"name": ..., "url": ...}`.
        """
        payload: dict[str, Any] = {
            "title": title,
            "start_time": start_time,
            "end_time": end_time,
            "organization_id": organization_id,
            "visibility": visibility,
            "hide_details": hide_details,
            "tag_ids": tag_ids if tag_ids is not None else [],
            "guest_organization_ids": (
                guest_organization_ids if guest_organization_ids is not None else []
            ),
            "links": links if links is not None else [],
        }
        for key, value in (
            ("description", description),
            ("location", location),
            ("location_url", location_url),
            ("group_id", group_id),
            ("poster_file_id", poster_file_id),
            ("video_file_id", video_file_id),
        ):
            if value is not None:
                payload[key] = value
        return await client.post("/events/", json=payload, require_auth=True)

    @mcp.tool()
    async def update_event(
        event_id: str,
        title: str | None = None,
        description: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
        location: str | None = None,
        location_url: str | None = None,
        visibility: str | None = None,
        group_id: str | None = None,
        tag_ids: list[str] | None = None,
        guest_organization_ids: list[str] | None = None,
        poster_file_id: str | None = None,
        video_file_id: str | None = None,
        hide_details: bool | None = None,
        featured: bool | None = None,
        links: list[dict[str, str]] | None = None,
    ) -> Any:
        """Update an existing event (PUT /api/events/{event_id}). Requires authentication."""
        payload = {
            key: value
            for key, value in {
                "title": title,
                "description": description,
                "start_time": start_time,
                "end_time": end_time,
                "location": location,
                "location_url": location_url,
                "visibility": visibility,
                "group_id": group_id,
                "tag_ids": tag_ids,
                "guest_organization_ids": guest_organization_ids,
                "poster_file_id": poster_file_id,
                "video_file_id": video_file_id,
                "hide_details": hide_details,
                "featured": featured,
                "links": links,
            }.items()
            if value is not None
        }
        return await client.put(f"/events/{event_id}", json=payload, require_auth=True)

    @mcp.tool()
    async def delete_event(event_id: str) -> Any:
        """Delete an event (DELETE /api/events/{event_id}). Requires authentication."""
        return await client.delete(f"/events/{event_id}", require_auth=True)

    @mcp.tool()
    async def list_my_events() -> Any:
        """List events created or managed by the current user (GET /api/events/my-events)."""
        return await client.get("/events/my-events", require_auth=True)

    @mcp.tool()
    async def list_draft_events() -> Any:
        """List draft events visible to the current user (GET /api/events/drafts)."""
        return await client.get("/events/drafts", require_auth=True)

    @mcp.tool()
    async def export_events(start_date: str, end_date: str) -> Any:
        """Export events within a date range (GET /api/events/export)."""
        return await client.get(
            "/events/export",
            params={"start_date": start_date, "end_date": end_date},
            require_auth=True,
        )

    @mcp.tool()
    async def check_overlapping_events(
        start_time: str,
        end_time: str,
        exclude_event_id: str | None = None,
    ) -> Any:
        """Check for events overlapping a time interval (GET /api/events/overlapping-check)."""
        return await client.get(
            "/events/overlapping-check",
            params={
                "start_time": start_time,
                "end_time": end_time,
                "exclude_event_id": exclude_event_id,
            },
            require_auth=True,
        )

    @mcp.tool()
    async def get_event_overlapping(event_id: str) -> Any:
        """List events overlapping the given event (GET /api/events/{event_id}/overlapping)."""
        return await client.get(f"/events/{event_id}/overlapping", require_auth=True)

    @mcp.tool()
    async def list_pending_approvals() -> Any:
        """List events awaiting approval (GET /api/events/pending-approvals)."""
        return await client.get("/events/pending-approvals", require_auth=True)

    @mcp.tool()
    async def list_processed_approvals() -> Any:
        """List previously processed event approvals (GET /api/events/processed-approvals)."""
        return await client.get("/events/processed-approvals", require_auth=True)

    @mcp.tool()
    async def approve_event(event_id: str) -> Any:
        """Approve a pending event (POST /api/events/{event_id}/approve)."""
        return await client.post(f"/events/{event_id}/approve", require_auth=True)

    @mcp.tool()
    async def reject_event(event_id: str, message: str) -> Any:
        """Reject a pending event with a reason (POST /api/events/{event_id}/reject)."""
        return await client.post(
            f"/events/{event_id}/reject",
            json={"message": message},
            require_auth=True,
        )

    @mcp.tool()
    async def reset_event_status(event_id: str) -> Any:
        """Reset an event's approval status (POST /api/events/{event_id}/reset-status)."""
        return await client.post(f"/events/{event_id}/reset-status", require_auth=True)

    @mcp.tool()
    async def toggle_event_reaction(event_id: str, emoji: str) -> Any:
        """Toggle an emoji reaction on an event (POST /api/events/{event_id}/react)."""
        return await client.post(
            f"/events/{event_id}/react",
            json={"emoji": emoji},
            require_auth=True,
        )

    @mcp.tool()
    async def list_event_reactions(event_id: str) -> Any:
        """List reactions on an event (GET /api/events/{event_id}/reactions)."""
        return await client.get(f"/events/{event_id}/reactions", require_auth=True)

    @mcp.tool()
    async def delete_event_reaction(event_id: str, user_id: str) -> Any:
        """Delete a user's reaction on an event (DELETE /api/events/{event_id}/reactions/{user_id})."""
        return await client.delete(f"/events/{event_id}/reactions/{user_id}", require_auth=True)
