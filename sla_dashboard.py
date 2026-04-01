"""
sla_dashboard.py
----------------
SLA compliance reporting dashboard for financial services service desks.

Calculates and reports:
  - Ticket volume by priority, category, and status
  - SLA compliance percentage (response and resolution)
  - Average resolution times
  - Breach analysis and top recurring issues
  - Weekly/monthly reporting summary

Designed for investment firm service desks managing ServiceNow-style ticket data.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from collections import defaultdict
from typing import Optional


# SLA targets in minutes (matching incident_manager.py)
SLA_TARGETS = {
    "P1": {"response_minutes": 60,   "resolution_minutes": 240},
    "P2": {"response_minutes": 120,  "resolution_minutes": 480},
    "P3": {"response_minutes": 240,  "resolution_minutes": 1440},
    "P4": {"response_minutes": 480,  "resolution_minutes": 4320},
}


def _parse_dt(value) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(value)


class SLADashboard:
    """
    SLA reporting dashboard for investment firm service desks.

    Accepts ticket data from ServiceNow-style exports (list of dicts)
    and produces SLA compliance, volume, and trend reports.

    Usage:
        dash = SLADashboard()
        dash.load_tickets(tickets_list)
        report = dash.generate_report(period="weekly")
        dash.print_summary(report)
    """

    def __init__(self) -> None:
        self._tickets: list[dict] = []

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------

    def load_tickets(self, source) -> int:
        """
        Load tickets from a list of dicts or a JSON file path.
        Returns the number of tickets loaded.
        """
        if isinstance(source, str):
            with open(source, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and "tickets" in data:
                tickets = data["tickets"]
            elif isinstance(data, list):
                tickets = data
            else:
                raise ValueError("JSON must be a list of tickets or {\"tickets\": [...]}")
        elif isinstance(source, list):
            tickets = source
        else:
            raise TypeError("source must be a list of dicts or a JSON file path")

        self._tickets = tickets
        return len(tickets)

    def add_ticket(self, ticket: dict) -> None:
        """Add a single ticket to the dashboard."""
        self._tickets.append(ticket)

    # ------------------------------------------------------------------
    # Reporting
    # ------------------------------------------------------------------

    def generate_report(self, period: str = "weekly") -> dict:
        """
        Generate an SLA compliance and volume report.

        Args:
            period: "weekly" (last 7 days), "monthly" (last 30 days), or "all"

        Returns:
            dict with volume, sla_compliance, avg_resolution_times, top_categories,
            breaches, and period metadata
        """
        now = datetime.utcnow()
        cutoff = self._get_cutoff(period, now)
        tickets = [t for t in self._tickets if self._in_period(t, cutoff)]

        report = {
            "period": period,
            "generated_at": now.isoformat(),
            "cutoff": cutoff.isoformat() if cutoff else None,
            "total_tickets": len(tickets),
            "volume_by_priority": self._volume_by_key(tickets, "priority"),
            "volume_by_category": self._volume_by_key(tickets, "category"),
            "volume_by_status": self._volume_by_key(tickets, "status"),
            "sla_compliance": self._sla_compliance(tickets),
            "avg_resolution_times": self._avg_resolution_times(tickets),
            "top_categories": self._top_n_categories(tickets, n=5),
            "breach_summary": self._breach_summary(tickets),
        }
        return report

    def print_summary(self, report: dict) -> None:
        """Print a human-readable summary of the report to stdout."""
        sep = "-" * 60
        print(sep)
        print(f"SERVICE DESK SLA REPORT — {report['period'].upper()}")
        print(f"Generated: {report['generated_at']}")
        print(sep)
        print(f"\nTotal Tickets: {report['total_tickets']}")

        print("\n--- Volume by Priority ---")
        for p, count in sorted(report["volume_by_priority"].items()):
            print(f"  {p}: {count}")

        print("\n--- Volume by Status ---")
        for s, count in sorted(report["volume_by_status"].items()):
            print(f"  {s}: {count}")

        print("\n--- SLA Compliance ---")
        sla = report["sla_compliance"]
        for priority, data in sorted(sla.items()):
            pct = data.get("resolution_compliance_pct", 0)
            total = data.get("total", 0)
            met = data.get("resolution_met", 0)
            print(f"  {priority}: {pct:.1f}% ({met}/{total} within SLA)")

        print("\n--- Average Resolution Times ---")
        for priority, avg_mins in sorted(report["avg_resolution_times"].items()):
            if avg_mins is not None:
                h, m = divmod(int(avg_mins), 60)
                print(f"  {priority}: {h}h {m}m avg")

        print("\n--- Top Categories (by volume) ---")
        for cat, count in report["top_categories"]:
            print(f"  {cat}: {count}")

        print("\n--- SLA Breaches ---")
        b = report["breach_summary"]
        print(f"  Total breached: {b.get('total_breached', 0)}")
        print(f"  P1 breaches: {b.get('p1_breached', 0)}")
        print(sep)

    # ------------------------------------------------------------------
    # Individual metric methods (also usable standalone)
    # ------------------------------------------------------------------

    def sla_compliance_pct(self, priority: Optional[str] = None) -> float:
        """Return overall or per-priority SLA resolution compliance percentage."""
        tickets = self._tickets
        if priority:
            tickets = [t for t in tickets if t.get("priority") == priority]
        resolved = [t for t in tickets if t.get("resolved_at")]
        if not resolved:
            return 100.0
        met = sum(1 for t in resolved if self._resolved_within_sla(t))
        return round(met / len(resolved) * 100, 1)

    def open_ticket_count(self) -> int:
        return sum(1 for t in self._tickets if t.get("status") not in ("closed", "resolved"))

    def tickets_at_risk(self) -> list[dict]:
        """Return open tickets within 30 minutes of SLA breach."""
        now = datetime.utcnow()
        at_risk = []
        for t in self._tickets:
            if t.get("status") in ("closed", "resolved"):
                continue
            deadline = _parse_dt(t.get("sla_resolution_deadline"))
            if deadline and timedelta(0) < (deadline - now) < timedelta(minutes=30):
                at_risk.append(t)
        return at_risk

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _get_cutoff(period: str, now: datetime) -> Optional[datetime]:
        if period == "weekly":
            return now - timedelta(days=7)
        elif period == "monthly":
            return now - timedelta(days=30)
        return None  # "all" — no cutoff

    @staticmethod
    def _in_period(ticket: dict, cutoff: Optional[datetime]) -> bool:
        if cutoff is None:
            return True
        created = _parse_dt(ticket.get("created_at"))
        return created is not None and created >= cutoff

    @staticmethod
    def _volume_by_key(tickets: list[dict], key: str) -> dict:
        counts: dict[str, int] = defaultdict(int)
        for t in tickets:
            val = t.get(key, "unknown")
            counts[str(val)] += 1
        return dict(counts)

    def _sla_compliance(self, tickets: list[dict]) -> dict:
        by_priority: dict[str, list] = defaultdict(list)
        for t in tickets:
            p = t.get("priority", "P4")
            by_priority[p].append(t)

        result = {}
        for priority, ts in by_priority.items():
            resolved = [t for t in ts if t.get("resolved_at")]
            met = sum(1 for t in resolved if self._resolved_within_sla(t))
            total = len(resolved)
            result[priority] = {
                "total": total,
                "resolution_met": met,
                "resolution_compliance_pct": round(met / total * 100, 1) if total else 100.0,
            }
        return result

    def _avg_resolution_times(self, tickets: list[dict]) -> dict:
        by_priority: dict[str, list[float]] = defaultdict(list)
        for t in tickets:
            created = _parse_dt(t.get("created_at"))
            resolved = _parse_dt(t.get("resolved_at"))
            if created and resolved and resolved > created:
                mins = (resolved - created).total_seconds() / 60
                by_priority[t.get("priority", "P4")].append(mins)
        return {
            p: round(sum(times) / len(times), 1) if times else None
            for p, times in by_priority.items()
        }

    @staticmethod
    def _top_n_categories(tickets: list[dict], n: int = 5) -> list[tuple]:
        counts: dict[str, int] = defaultdict(int)
        for t in tickets:
            counts[t.get("category", "Other")] += 1
        return sorted(counts.items(), key=lambda x: x[1], reverse=True)[:n]

    def _breach_summary(self, tickets: list[dict]) -> dict:
        breached = [t for t in tickets if self._is_breached(t)]
        p1_breached = [t for t in breached if t.get("priority") == "P1"]
        return {
            "total_breached": len(breached),
            "p1_breached": len(p1_breached),
            "breach_rate_pct": round(len(breached) / len(tickets) * 100, 1) if tickets else 0.0,
        }

    @staticmethod
    def _resolved_within_sla(ticket: dict) -> bool:
        created = _parse_dt(ticket.get("created_at"))
        resolved = _parse_dt(ticket.get("resolved_at"))
        priority = ticket.get("priority", "P4")
        if not created or not resolved:
            return False
        target_mins = SLA_TARGETS.get(priority, SLA_TARGETS["P4"])["resolution_minutes"]
        return (resolved - created).total_seconds() / 60 <= target_mins

    @staticmethod
    def _is_breached(ticket: dict) -> bool:
        deadline = _parse_dt(ticket.get("sla_resolution_deadline"))
        if not deadline:
            return False
        resolved = _parse_dt(ticket.get("resolved_at"))
        if resolved:
            return resolved > deadline
        return datetime.utcnow() > deadline
