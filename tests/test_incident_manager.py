"""
Tests for incident_manager.py
"""
import pytest
from datetime import datetime
from incident_manager import IncidentManager, IncidentTicket, SLA_TARGETS, PRIORITY_MAP


class TestIncidentLogging:
    def setup_method(self):
        self.mgr = IncidentManager()

    def test_log_incident_returns_dict(self):
        ticket = self.mgr.log_incident("VDI not loading", "Desktop/VDI", "High", "j.smith@firm.com")
        assert isinstance(ticket, dict)
        assert ticket["title"] == "VDI not loading"

    def test_log_incident_assigns_id(self):
        ticket = self.mgr.log_incident("VDI not loading", "Desktop/VDI", "High", "j.smith@firm.com")
        assert len(ticket["id"]) == 8

    def test_log_incident_maps_priority_high_to_p2(self):
        ticket = self.mgr.log_incident("Test", "Desktop/VDI", "High", "user@firm.com")
        assert ticket["priority"] == "P2"

    def test_log_incident_maps_priority_critical_to_p1(self):
        ticket = self.mgr.log_incident("Test", "Desktop/VDI", "Critical", "user@firm.com")
        assert ticket["priority"] == "P1"

    def test_log_incident_maps_priority_medium_to_p3(self):
        ticket = self.mgr.log_incident("Test", "Desktop/VDI", "Medium", "user@firm.com")
        assert ticket["priority"] == "P3"

    def test_log_incident_maps_priority_low_to_p4(self):
        ticket = self.mgr.log_incident("Test", "Desktop/VDI", "Low", "user@firm.com")
        assert ticket["priority"] == "P4"

    def test_log_incident_initial_status_open(self):
        ticket = self.mgr.log_incident("Test", "Desktop/VDI", "High", "user@firm.com")
        assert ticket["status"] == "open"

    def test_log_incident_invalid_priority_raises(self):
        with pytest.raises(ValueError, match="Invalid priority"):
            self.mgr.log_incident("Test", "Desktop/VDI", "Urgent", "user@firm.com")

    def test_log_incident_invalid_category_raises(self):
        with pytest.raises(ValueError, match="Invalid category"):
            self.mgr.log_incident("Test", "InvalidCat", "High", "user@firm.com")

    def test_log_incident_sla_deadlines_set(self):
        ticket = self.mgr.log_incident("Test", "Desktop/VDI", "P1", "user@firm.com")
        assert ticket["sla_response_deadline"] is not None
        assert ticket["sla_resolution_deadline"] is not None


class TestIncidentLifecycle:
    def setup_method(self):
        self.mgr = IncidentManager()
        self.ticket = self.mgr.log_incident("FSLogix error", "Desktop/VDI", "P2", "user@firm.com")
        self.tid = self.ticket["id"]

    def test_triage_changes_status(self):
        t = self.mgr.triage(self.tid, assigned_to="desk1@firm.com")
        assert t["status"] == "triaged"

    def test_triage_sets_assigned_to(self):
        t = self.mgr.triage(self.tid, assigned_to="desk1@firm.com")
        assert t["assigned_to"] == "desk1@firm.com"

    def test_escalate_changes_status(self):
        self.mgr.triage(self.tid)
        t = self.mgr.escalate(self.tid, to_line=2, reason="Complex VDI fault")
        assert t["status"] == "escalated"
        assert t["line"] == 2

    def test_escalate_invalid_line_raises(self):
        with pytest.raises(ValueError):
            self.mgr.escalate(self.tid, to_line=5)

    def test_resolve_changes_status(self):
        self.mgr.triage(self.tid)
        t = self.mgr.resolve(self.tid, resolution="Rebuilt FSLogix container", root_cause="Corrupt profile")
        assert t["status"] == "resolved"
        assert t["resolution"] == "Rebuilt FSLogix container"

    def test_close_after_resolve(self):
        self.mgr.triage(self.tid)
        self.mgr.resolve(self.tid, resolution="Fixed")
        t = self.mgr.close(self.tid)
        assert t["status"] == "closed"

    def test_close_without_resolve_raises(self):
        self.mgr.triage(self.tid)
        with pytest.raises(ValueError):
            self.mgr.close(self.tid)

    def test_get_ticket_returns_correct(self):
        t = self.mgr.get_ticket(self.tid)
        assert t["id"] == self.tid

    def test_unknown_ticket_raises(self):
        with pytest.raises(KeyError):
            self.mgr.get_ticket("XXXXXXXX")

    def test_list_open_tickets_sorted_by_priority(self):
        self.mgr.log_incident("P4 ticket", "Other", "P4", "a@firm.com")
        self.mgr.log_incident("P1 ticket", "Desktop/VDI", "P1", "b@firm.com")
        tickets = self.mgr.list_open_tickets()
        priorities = [t["priority"] for t in tickets]
        assert priorities[0] == "P1"
