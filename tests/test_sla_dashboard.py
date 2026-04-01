"""
Tests for sla_dashboard.py
"""
import pytest
from datetime import datetime, timedelta
from sla_dashboard import SLADashboard


def make_ticket(
    priority="P3",
    category="Desktop/VDI",
    status="closed",
    created_offset_mins=-120,
    resolved_offset_mins=-30,
):
    """Helper to create a synthetic ticket dict."""
    now = datetime.utcnow()
    created_at = now + timedelta(minutes=created_offset_mins)
    resolved_at = (now + timedelta(minutes=resolved_offset_mins)) if resolved_offset_mins is not None else None

    # SLA resolution deadline
    sla_targets = {"P1": 240, "P2": 480, "P3": 1440, "P4": 4320}
    sla_mins = sla_targets.get(priority, 1440)
    deadline = created_at + timedelta(minutes=sla_mins)

    return {
        "priority": priority,
        "category": category,
        "status": status,
        "created_at": created_at.isoformat(),
        "resolved_at": resolved_at.isoformat() if resolved_at else None,
        "sla_resolution_deadline": deadline.isoformat(),
    }


class TestSLADashboard:
    def setup_method(self):
        self.dash = SLADashboard()

    def test_load_tickets_from_list(self):
        tickets = [make_ticket(), make_ticket()]
        count = self.dash.load_tickets(tickets)
        assert count == 2

    def test_generate_report_returns_dict(self):
        self.dash.load_tickets([make_ticket()])
        report = self.dash.generate_report(period="all")
        assert isinstance(report, dict)

    def test_report_total_tickets_matches_loaded(self):
        tickets = [make_ticket() for _ in range(5)]
        self.dash.load_tickets(tickets)
        report = self.dash.generate_report(period="all")
        assert report["total_tickets"] == 5

    def test_volume_by_priority_counts_correctly(self):
        tickets = [
            make_ticket(priority="P1"),
            make_ticket(priority="P1"),
            make_ticket(priority="P2"),
        ]
        self.dash.load_tickets(tickets)
        report = self.dash.generate_report(period="all")
        assert report["volume_by_priority"]["P1"] == 2
        assert report["volume_by_priority"]["P2"] == 1

    def test_volume_by_category_counts_correctly(self):
        tickets = [
            make_ticket(category="Desktop/VDI"),
            make_ticket(category="Desktop/VDI"),
            make_ticket(category="Network / Connectivity"),
        ]
        self.dash.load_tickets(tickets)
        report = self.dash.generate_report(period="all")
        assert report["volume_by_category"]["Desktop/VDI"] == 2

    def test_sla_compliance_100_pct_when_all_within_sla(self):
        # P3 SLA = 1440 mins; resolve after 120 mins = well within
        tickets = [make_ticket(priority="P3", created_offset_mins=-200, resolved_offset_mins=-10)]
        self.dash.load_tickets(tickets)
        report = self.dash.generate_report(period="all")
        assert report["sla_compliance"]["P3"]["resolution_compliance_pct"] == 100.0

    def test_sla_compliance_0_pct_when_all_breached(self):
        # P1 SLA = 240 mins; resolve after 300 mins = breach
        now = datetime.utcnow()
        created = now - timedelta(minutes=320)
        resolved = now - timedelta(minutes=10)
        deadline = created + timedelta(minutes=240)
        ticket = {
            "priority": "P1",
            "category": "Desktop/VDI",
            "status": "closed",
            "created_at": created.isoformat(),
            "resolved_at": resolved.isoformat(),
            "sla_resolution_deadline": deadline.isoformat(),
        }
        self.dash.load_tickets([ticket])
        report = self.dash.generate_report(period="all")
        assert report["sla_compliance"]["P1"]["resolution_compliance_pct"] == 0.0

    def test_avg_resolution_times_calculated(self):
        # Created 200 mins ago, resolved 10 mins ago => ~190 mins resolution
        tickets = [make_ticket(priority="P3", created_offset_mins=-200, resolved_offset_mins=-10)]
        self.dash.load_tickets(tickets)
        report = self.dash.generate_report(period="all")
        avg = report["avg_resolution_times"].get("P3")
        assert avg is not None
        assert 180 <= avg <= 200  # roughly 190 mins

    def test_top_categories_sorted_by_count(self):
        tickets = (
            [make_ticket(category="Desktop/VDI")] * 5 +
            [make_ticket(category="Network / Connectivity")] * 2 +
            [make_ticket(category="Application Support")] * 1
        )
        self.dash.load_tickets(tickets)
        report = self.dash.generate_report(period="all")
        top = report["top_categories"]
        assert top[0][0] == "Desktop/VDI"
        assert top[0][1] == 5

    def test_open_ticket_count(self):
        tickets = [
            make_ticket(status="open", resolved_offset_mins=None),
            make_ticket(status="closed"),
        ]
        self.dash.load_tickets(tickets)
        assert self.dash.open_ticket_count() == 1

    def test_sla_compliance_pct_overall(self):
        tickets = [
            make_ticket(priority="P3", created_offset_mins=-200, resolved_offset_mins=-10),
        ]
        self.dash.load_tickets(tickets)
        pct = self.dash.sla_compliance_pct()
        assert pct == 100.0

    def test_add_ticket_increments_total(self):
        self.dash.load_tickets([make_ticket()])
        self.dash.add_ticket(make_ticket())
        report = self.dash.generate_report(period="all")
        assert report["total_tickets"] == 2

    def test_breach_summary_zero_breaches_when_all_within_sla(self):
        tickets = [make_ticket(priority="P3", created_offset_mins=-100, resolved_offset_mins=-10)]
        self.dash.load_tickets(tickets)
        report = self.dash.generate_report(period="all")
        assert report["breach_summary"]["total_breached"] == 0

    def test_load_tickets_invalid_type_raises(self):
        with pytest.raises(TypeError):
            self.dash.load_tickets(42)
