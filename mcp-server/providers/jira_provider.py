"""Jira provider — manages requirements and tickets."""
from __future__ import annotations
import uuid
from .base_provider import BaseProvider


class JiraProvider(BaseProvider):
    provider_name = "jira"

    def __init__(self):
        super().__init__()
        self._tickets: dict[str, dict] = {}  # demo store

    async def create_ticket(
        self, project: str, title: str, description: str,
        issue_type: str = "Story",
    ) -> dict:
        ticket_id = f"{project}-{len(self._tickets) + 1}"
        ticket = {
            "id": ticket_id,
            "project": project,
            "title": title,
            "description": description,
            "issue_type": issue_type,
            "status": "To Do",
        }
        self._tickets[ticket_id] = ticket
        if not self.demo_mode:
            # Real Jira API call would go here
            pass
        return ticket

    async def update_ticket(
        self, ticket_id: str, status: str = None, fields: dict = None,
    ) -> dict:
        ticket = self._tickets.get(ticket_id, {"id": ticket_id})
        if status:
            ticket["status"] = status
        if fields:
            ticket.update(fields)
        self._tickets[ticket_id] = ticket
        return ticket

    async def list_tickets(self, project: str, jql: str = None) -> dict:
        tickets = [
            t for t in self._tickets.values()
            if t.get("project") == project
        ]
        return {"tickets": tickets, "total": len(tickets)}
