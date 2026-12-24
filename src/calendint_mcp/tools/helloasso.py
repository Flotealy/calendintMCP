"""HelloAsso payment forms, entries, ticket validation, and billeteries tools (all require auth)."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from calendint_mcp.client import CalendintClient


def register(mcp: MCPServer, client: CalendintClient) -> None:
    """Register HelloAsso tools on the MCP server (credentials write endpoint omitted)."""

    @mcp.tool()
    async def get_helloasso_status(org_id: str) -> Any:
        """Check whether HelloAsso is configured for an organization (GET /api/helloasso/status/{org_id})."""
        return await client.get(f"/helloasso/status/{org_id}", require_auth=True)

    @mcp.tool()
    async def get_event_payment_form(event_id: str) -> Any:
        """Get the payment form for an event (GET /api/helloasso/events/{event_id}/payment-form)."""
        return await client.get(f"/helloasso/events/{event_id}/payment-form", require_auth=True)

    @mcp.tool()
    async def create_event_payment_form(
        event_id: str,
        total_amount_cents: int,
        item_name: str,
        options: list[dict[str, Any]] | None = None,
    ) -> Any:
        """Create a payment form for an event (POST /api/helloasso/events/{event_id}/payment-form)."""
        return await client.post(
            f"/helloasso/events/{event_id}/payment-form",
            json={
                "total_amount_cents": total_amount_cents,
                "item_name": item_name,
                "options": options if options is not None else [],
            },
            require_auth=True,
        )

    @mcp.tool()
    async def update_event_payment_form(
        event_id: str,
        item_name: str | None = None,
        total_amount_cents: int | None = None,
        options: list[dict[str, Any]] | None = None,
        is_open: bool | None = None,
    ) -> Any:
        """Update an event payment form (PUT /api/helloasso/events/{event_id}/payment-form)."""
        payload = {
            key: value
            for key, value in {
                "item_name": item_name,
                "total_amount_cents": total_amount_cents,
                "options": options,
                "is_open": is_open,
            }.items()
            if value is not None
        }
        return await client.put(
            f"/helloasso/events/{event_id}/payment-form",
            json=payload,
            require_auth=True,
        )

    @mcp.tool()
    async def delete_event_payment_form(event_id: str) -> Any:
        """Delete an event payment form (DELETE /api/helloasso/events/{event_id}/payment-form)."""
        return await client.delete(
            f"/helloasso/events/{event_id}/payment-form",
            require_auth=True,
        )

    @mcp.tool()
    async def approve_event_payment_form(event_id: str) -> Any:
        """Approve an event payment form (POST /api/helloasso/events/{event_id}/payment-form/approve)."""
        return await client.post(
            f"/helloasso/events/{event_id}/payment-form/approve",
            require_auth=True,
        )

    @mcp.tool()
    async def reject_event_payment_form(event_id: str, rejection_message: str) -> Any:
        """Reject an event payment form (POST /api/helloasso/events/{event_id}/payment-form/reject)."""
        return await client.post(
            f"/helloasso/events/{event_id}/payment-form/reject",
            json={"rejection_message": rejection_message},
            require_auth=True,
        )

    @mcp.tool()
    async def initiate_event_payment(
        event_id: str,
        selected_option_ids: list[str] | None = None,
    ) -> Any:
        """Initiate a HelloAsso checkout for an event (POST /api/helloasso/events/{event_id}/initiate-payment)."""
        return await client.post(
            f"/helloasso/events/{event_id}/initiate-payment",
            json={"selected_option_ids": selected_option_ids if selected_option_ids else []},
            require_auth=True,
        )

    @mcp.tool()
    async def check_event_payment_status(event_id: str) -> Any:
        """Check payment status for the current user's event entry (POST /api/helloasso/events/{event_id}/check-payment-status)."""
        return await client.post(
            f"/helloasso/events/{event_id}/check-payment-status",
            require_auth=True,
        )

    @mcp.tool()
    async def get_my_payment_forms(time_filter: str | None = None) -> Any:
        """List payment forms managed by the current user (GET /api/helloasso/my-payment-forms)."""
        return await client.get(
            "/helloasso/my-payment-forms",
            params={"time_filter": time_filter},
            require_auth=True,
        )

    @mcp.tool()
    async def get_my_payment_entries() -> Any:
        """List the current user's payment entries (GET /api/helloasso/my-entries)."""
        return await client.get("/helloasso/my-entries", require_auth=True)

    @mcp.tool()
    async def get_my_event_entry(event_id: str) -> Any:
        """Get the current user's payment entry for an event (GET /api/helloasso/events/{event_id}/my-entry)."""
        return await client.get(f"/helloasso/events/{event_id}/my-entry", require_auth=True)

    @mcp.tool()
    async def list_pending_payment_forms(org_id: str) -> Any:
        """List pending payment forms for an organization (GET /api/helloasso/pending-forms/{org_id})."""
        return await client.get(f"/helloasso/pending-forms/{org_id}", require_auth=True)

    @mcp.tool()
    async def get_event_payment_entries(event_id: str) -> Any:
        """List all payment entries for an event (GET /api/helloasso/events/{event_id}/payment-form/entries)."""
        return await client.get(
            f"/helloasso/events/{event_id}/payment-form/entries",
            require_auth=True,
        )

    @mcp.tool()
    async def export_event_payment_entries(event_id: str) -> Any:
        """Export event payment entries (GET /api/helloasso/events/{event_id}/payment-form/entries/export)."""
        return await client.get(
            f"/helloasso/events/{event_id}/payment-form/entries/export",
            require_auth=True,
        )

    @mcp.tool()
    async def export_org_checkouts(
        org_id: str,
        date_start: str | None = None,
        date_end: str | None = None,
    ) -> Any:
        """Export checkouts for an organization (GET /api/helloasso/{org_id}/checkouts/export)."""
        return await client.get(
            f"/helloasso/{org_id}/checkouts/export",
            params={"date_start": date_start, "date_end": date_end},
            require_auth=True,
        )

    @mcp.tool()
    async def get_event_validation_entries(event_id: str) -> Any:
        """List ticket validation entries for an event (GET /api/helloasso/events/{event_id}/validation-entries)."""
        return await client.get(
            f"/helloasso/events/{event_id}/validation-entries",
            require_auth=True,
        )

    @mcp.tool()
    async def validate_payment_entry(entry_id: str) -> Any:
        """Validate a payment/ticket entry (POST /api/helloasso/entries/{entry_id}/validate)."""
        return await client.post(
            f"/helloasso/entries/{entry_id}/validate",
            require_auth=True,
        )

    @mcp.tool()
    async def cancel_payment_entry(entry_id: str) -> Any:
        """Cancel a payment/ticket entry (POST /api/helloasso/entries/{entry_id}/cancel)."""
        return await client.post(
            f"/helloasso/entries/{entry_id}/cancel",
            require_auth=True,
        )

    @mcp.tool()
    async def search_event_attendees(event_id: str, q: str | None = None) -> Any:
        """Search attendees for an event (GET /api/helloasso/events/{event_id}/attendee-search)."""
        return await client.get(
            f"/helloasso/events/{event_id}/attendee-search",
            params={"q": q},
            require_auth=True,
        )

    @mcp.tool()
    async def bulk_resolve_event_attendees(event_id: str, queries: list[str]) -> Any:
        """Bulk-resolve attendees for an event (POST /api/helloasso/events/{event_id}/attendee-bulk-resolve)."""
        return await client.post(
            f"/helloasso/events/{event_id}/attendee-bulk-resolve",
            json={"queries": queries},
            require_auth=True,
        )

    @mcp.tool()
    async def batch_lookup_users(ids: list[str]) -> Any:
        """Look up multiple users by ID (POST /api/helloasso/users/batch-lookup)."""
        return await client.post(
            "/helloasso/users/batch-lookup",
            json={"ids": ids},
            require_auth=True,
        )

    @mcp.tool()
    async def create_manual_payment_entry(
        event_id: str,
        attendee_name: str,
        payment_type: str = "cash",
        amount_cents: int | None = None,
        selected_option_ids: list[str] | None = None,
        note: str | None = None,
    ) -> Any:
        """Create a manual payment entry for an event (POST /api/helloasso/events/{event_id}/manual-entry).

        `payment_type`: helloasso, credit_card, cash, cheque, exchange, none, other.
        """
        payload: dict[str, Any] = {
            "attendee_name": attendee_name,
            "payment_type": payment_type,
            "selected_option_ids": selected_option_ids if selected_option_ids else [],
        }
        if amount_cents is not None:
            payload["amount_cents"] = amount_cents
        if note is not None:
            payload["note"] = note
        return await client.post(
            f"/helloasso/events/{event_id}/manual-entry",
            json=payload,
            require_auth=True,
        )

    @mcp.tool()
    async def list_org_billeteries(org_id: str) -> Any:
        """List HelloAsso billeteries for an organization (GET /api/helloasso/{org_id}/billeteries)."""
        return await client.get(f"/helloasso/{org_id}/billeteries", require_auth=True)

    @mcp.tool()
    async def get_event_billeterie(event_id: str) -> Any:
        """Get the linked HelloAsso billeterie for an event (GET /api/helloasso/events/{event_id}/payment-form/billeterie)."""
        return await client.get(
            f"/helloasso/events/{event_id}/payment-form/billeterie",
            require_auth=True,
        )

    @mcp.tool()
    async def link_event_billeterie(
        event_id: str,
        org_id: str,
        form_slug: str,
        form_title: str,
        form_type: str = "Event",
    ) -> Any:
        """Link a HelloAsso billeterie to an event (POST /api/helloasso/events/{event_id}/payment-form/billeterie)."""
        return await client.post(
            f"/helloasso/events/{event_id}/payment-form/billeterie",
            json={
                "org_id": org_id,
                "form_slug": form_slug,
                "form_type": form_type,
                "form_title": form_title,
            },
            require_auth=True,
        )

    @mcp.tool()
    async def unlink_event_billeterie(event_id: str) -> Any:
        """Unlink the HelloAsso billeterie from an event (DELETE /api/helloasso/events/{event_id}/payment-form/billeterie)."""
        return await client.delete(
            f"/helloasso/events/{event_id}/payment-form/billeterie",
            require_auth=True,
        )

    @mcp.tool()
    async def import_billeterie_attendees(event_id: str) -> Any:
        """Import attendees from a linked HelloAsso billeterie (POST /api/helloasso/events/{event_id}/payment-form/billeterie/import)."""
        return await client.post(
            f"/helloasso/events/{event_id}/payment-form/billeterie/import",
            require_auth=True,
        )
