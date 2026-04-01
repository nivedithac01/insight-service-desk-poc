"""
incident_manager.py
-------------------
ITIL-aligned incident lifecycle management for financial services service desks.

Supports the full incident lifecycle:
  LOG -> TRIAGE -> ESCALATE -> RESOLVE -> CLOSE

SLA targets (aligned to typical investment firm SLAs):
  - P1 Critical:   1 hour response,   4 hours resolution
  - P2 High:       2 hours response,   8 hours resolution
  - P3 Medium:     4 hours response,  24 hours resolution
  - P4 Low:        8 hours response,  72 hours resolution
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Optional


# SLA targets in minutes
SLA_TARGETS = {
    "P1": {"response_minutes": 60,   "resolution_minutes": 240},
    "P2": {"response_minutes": 120,  "resolution_minutes": 480},
    "P3": {"response_minutes": 240,  "resolution_minutes": 1440},
    "P4": {"response_minutes": 480,  "resolution_minutes": 4320},
}

PRIORITY_MAP = {
    "critical": "P1",
    "high":     "P2",
    "medium":   "P3",
    "low":      "P4",
    # Allow direct P-notation too
    "p1": "P1", "p2": "P2", "p3": "P3", "p4": "P4",
}

VALID_STATUSES = {"open", "triaged", "in_progress", "escalated", "resolved", "closed"}

CATEGORIES = {
    "Desktop/VDI",
    "Active Directory / Identity",
    "Microsoft 365 / Email",
    "Network / Connectivity",
    "Security / Access Control",
    "Hardware / Peripheral",
    "Application Support",
    "Other",
}


class IncidentTicket:
    """Represents a single ITIL incident ticket."""

    def __init__(
        self,
        title: str,
        category: str,
        priority: str,
        user: str,
        description: str = "",
    ):
        raw_priority = priority.strip().lower()
        resolved_priority = PRIORITY_MAP.get(raw_priority)
        if resolved_priority is None:
            raise ValueError(
                f"Invalid priority '{priority}'. "
                f"Valid values: {list(PRIORITY_MAP.keys())}"
            )
        if category not in CATEGORIES:
            raise ValueError(
                f"Invalid category '{category}'. "
                f"Valid categories: {sorted(CATEGORIES)}"
            )

        self.id: str = str(uuid.uuid4())[:8].upper()
        self.title: str = title
        self.category: str = category
        self.priority: str = resolved_priority
        self.user: str = user
        self.description: str = description
        self.status: str = "open"
        self.assigned_to: Optional[str] = None
        self.line: int = 1
        self.escalation_reason: Optional[str] = None
        self.resolution: Optional[str] = None
        self.root_cause: Optional[str] = None

        self.created_at: datetime = datetime.utcnow()
        self.triaged_at: Optional[datetime] = None
        self.escalated_at: Optional[datetime] = None
        self.resolved_at: Optional[datetime] = None
        self.closed_at: Optional[datetime] = None
        self.history: list[dict] = []

        # Calculate SLA deadlines
        sla = SLA_TARGETS[self.priority]
        self.sla_response_deadline: datetime = self.created_at + timedelta(
            minutes=sla["response_minutes"]
        )
        self.sla_resolution_deadline: datetime = self.created_at + timedelta(
            minutes=sla["resolution_minutes"]
        )

        self._log_history("created", f"Ticket created. Priority: {self.priority}, Category: {self.category}")

    def _log_history(self, action: str, note: str) -> None:
        self.history.append(
            {"timestamp": datetime.utcnow().isoformat(), "action": action, "note": note}
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "priority": self.priority,
            "user": self.user,
            "status": self.status,
            "assigned_to": self.assigned_to,
            "line": self.line,
            "escalation_reason": self.escalation_reason,
            "resolution": self.resolution,
            "root_cause": self.root_cause,
            "created_at": self.created_at.isoformat(),
            "sla_response_deadline": self.sla_response_deadline.isoformat(),
            "sla_resolution_deadline": self.sla_resolution_deadline.isoformat(),
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "closed_at": self.closed_at.isoformat() if self.closed_at else None,
            "history": self.history,
        }


class IncidentManager:
    """
    ITIL-aligned service desk incident manager.

    Manages the full lifecycle: LOG -> TRIAGE -> ESCALATE -> RESOLVE -> CLOSE

    Usage:
        mgr = IncidentManager()
        ticket = mgr.log_incident("VDI not loading", "Desktop/VDI", "High", "j.smith@firm.com")
        mgr.triage(ticket["id"], assigned_to="servicedesk@firm.com")
        mgr.escalate(ticket["id"], to_line=2, reason="FSLogix container corruption")
        mgr.resolve(ticket["id"], resolution="Rebuilt profile container", root_cause="FSLogix corrupt")
        mgr.close(ticket["id"])
    """

    def __init__(self) -> None:
        self._tickets: dict[str, IncidentTicket] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def log_incident(
        self,
        title: str,
        category: str,
        priority: str,
        user: str,
        description: str = "",
    ) -> dict:
        """Log a new incident and return its ticket dict."""
        ticket = IncidentTicket(title, category, priority, user, description)
        self._tickets[ticket.id] = ticket
        return ticket.to_dict()

    def triage(self, ticket_id: str, assigned_to: Optional[str] = None) -> dict:
        """Mark ticket as triaged and optionally assign it."""
        ticket = self._get(ticket_id)
        self._assert_status(ticket, allowed={"open"})
        ticket.status = "triaged"
        ticket.triaged_at = datetime.utcnow()
        if assigned_to:
            ticket.assigned_to = assigned_to
        ticket._log_history("triaged", f"Triaged by {assigned_to or 'unassigned'}")
        return ticket.to_dict()

    def start_work(self, ticket_id: str, assigned_to: Optional[str] = None) -> dict:
        """Move ticket to in_progress."""
        ticket = self._get(ticket_id)
        self._assert_status(ticket, allowed={"open", "triaged"})
        ticket.status = "in_progress"
        if assigned_to:
            ticket.assigned_to = assigned_to
        ticket._log_history("in_progress", f"Work started by {assigned_to or ticket.assigned_to or 'unassigned'}")
        return ticket.to_dict()

    def escalate(self, ticket_id: str, to_line: int = 2, reason: str = "") -> dict:
        """Escalate ticket to a higher support line."""
        if to_line not in (2, 3):
            raise ValueError("to_line must be 2 or 3")
        ticket = self._get(ticket_id)
        self._assert_status(ticket, allowed={"open", "triaged", "in_progress"})
        ticket.status = "escalated"
        ticket.line = to_line
        ticket.escalation_reason = reason
        ticket.escalated_at = datetime.utcnow()
        ticket._log_history(
            "escalated",
            f"Escalated to {to_line}nd/rd Line Support. Reason: {reason or 'not specified'}"
        )
        return ticket.to_dict()

    def resolve(
        self,
        ticket_id: str,
        resolution: str,
        root_cause: Optional[str] = None,
    ) -> dict:
        """Resolve an incident with a resolution note and optional root cause."""
        ticket = self._get(ticket_id)
        self._assert_status(ticket, allowed={"open", "triaged", "in_progress", "escalated"})
        ticket.status = "resolved"
        ticket.resolution = resolution
        ticket.root_cause = root_cause
        ticket.resolved_at = datetime.utcnow()
        ticket._log_history(
            "resolved",
            f"Resolved: {resolution}. Root cause: {root_cause or 'not identified'}"
        )
        return ticket.to_dict()

    def close(self, ticket_id: str) -> dict:
        """Close a resolved ticket."""
        ticket = self._get(ticket_id)
        self._assert_status(ticket, allowed={"resolved"})
        ticket.status = "closed"
        ticket.closed_at = datetime.utcnow()
        ticket._log_history("closed", "Ticket closed.")
        return ticket.to_dict()

    def get_ticket(self, ticket_id: str) -> dict:
        """Return ticket details by ID."""
        return self._get(ticket_id).to_dict()

    def list_open_tickets(self) -> list[dict]:
        """Return all non-closed tickets, sorted by priority."""
        priority_order = {"P1": 0, "P2": 1, "P3": 2, "P4": 3}
        open_tickets = [
            t for t in self._tickets.values() if t.status != "closed"
        ]
        return [
            t.to_dict()
            for t in sorted(open_tickets, key=lambda x: priority_order[x.priority])
        ]

    def check_sla_breaches(self) -> list[dict]:
        """Return all tickets that have breached or are at risk of breaching SLA."""
        now = datetime.utcnow()
        breaches = []
        for ticket in self._tickets.values():
            if ticket.status in ("closed", "resolved"):
                continue
            breached = now > ticket.sla_resolution_deadline
            at_risk = not breached and (
                ticket.sla_resolution_deadline - now < timedelta(minutes=30)
            )
            if breached or at_risk:
                t = ticket.to_dict()
                t["sla_status"] = "BREACHED" if breached else "AT_RISK"
                breaches.append(t)
        return breaches

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get(self, ticket_id: str) -> IncidentTicket:
        ticket = self._tickets.get(ticket_id)
        if ticket is None:
            raise KeyError(f"Ticket '{ticket_id}' not found")
        return ticket

    @staticmethod
    def _assert_status(ticket: IncidentTicket, allowed: set) -> None:
        if ticket.status not in allowed:
            raise ValueError(
                f"Ticket {ticket.id} has status '{ticket.status}'. "
                f"Allowed statuses for this action: {allowed}"
            )
