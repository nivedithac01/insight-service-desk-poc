"""
Tests for ad_provisioning.py
"""
import pytest
from ad_provisioning import ADProvisioner


class TestUserProvisioning:
    def setup_method(self):
        self.prov = ADProvisioner(domain="insightinvestment.com")

    def test_create_user_returns_dict(self):
        user = self.prov.create_user("j.smith", "Jane Smith", "Fixed Income")
        assert isinstance(user, dict)

    def test_create_user_email_uses_domain(self):
        user = self.prov.create_user("j.smith", "Jane Smith", "Fixed Income")
        assert user["email"] == "j.smith@insightinvestment.com"

    def test_create_user_default_groups_assigned(self):
        user = self.prov.create_user("j.smith", "Jane Smith", "Fixed Income")
        assert "All Staff" in user["groups"]
        assert "VPN Users" in user["groups"]
        assert "M365 Licenced" in user["groups"]

    def test_create_user_additional_groups_merged(self):
        user = self.prov.create_user("j.smith", "Jane Smith", "Fixed Income",
                                      groups=["Trading Floor"])
        assert "Trading Floor" in user["groups"]

    def test_create_user_invalid_department_raises(self):
        with pytest.raises(ValueError, match="Unknown department"):
            self.prov.create_user("t.jones", "Tom Jones", "Unicorn Department")

    def test_create_user_duplicate_raises(self):
        self.prov.create_user("j.smith", "Jane Smith", "Technology")
        with pytest.raises(ValueError, match="already exists"):
            self.prov.create_user("j.smith", "Jane Smith Again", "Technology")

    def test_create_user_invalid_username_raises(self):
        with pytest.raises(ValueError, match="Invalid username"):
            self.prov.create_user("j smith!", "Jane Smith", "Technology")

    def test_create_user_invalid_group_raises(self):
        with pytest.raises(ValueError, match="not in group catalogue"):
            self.prov.create_user("j.smith", "Jane Smith", "Technology",
                                   groups=["FakeGroup99"])

    def test_disable_user_sets_enabled_false(self):
        self.prov.create_user("j.smith", "Jane Smith", "Fixed Income")
        user = self.prov.disable_user("j.smith", reason="Leaver")
        assert user["enabled"] is False

    def test_disable_already_disabled_raises(self):
        self.prov.create_user("j.smith", "Jane Smith", "Fixed Income")
        self.prov.disable_user("j.smith")
        with pytest.raises(ValueError, match="already disabled"):
            self.prov.disable_user("j.smith")

    def test_reset_password_returns_new_password(self):
        self.prov.create_user("j.smith", "Jane Smith", "Fixed Income")
        result = self.prov.reset_password("j.smith")
        assert "new_temp_password" in result
        assert result["must_change_on_login"] is True

    def test_reset_mfa_clears_enrolment(self):
        self.prov.create_user("j.smith", "Jane Smith", "Technology")
        self.prov.enrol_mfa("j.smith")
        result = self.prov.reset_mfa("j.smith")
        assert result["mfa_cleared"] is True
        user = self.prov.get_user("j.smith")
        assert user["mfa_enrolled"] is False

    def test_enrol_mfa_sets_enrolled(self):
        self.prov.create_user("j.smith", "Jane Smith", "Technology")
        self.prov.enrol_mfa("j.smith")
        user = self.prov.get_user("j.smith")
        assert user["mfa_enrolled"] is True

    def test_add_to_group_succeeds(self):
        self.prov.create_user("j.smith", "Jane Smith", "Equities")
        result = self.prov.add_to_group("j.smith", "Bloomberg Terminal Users")
        assert "Bloomberg Terminal Users" in result["groups"]

    def test_remove_from_group_succeeds(self):
        self.prov.create_user("j.smith", "Jane Smith", "Equities",
                               groups=["Bloomberg Terminal Users"])
        result = self.prov.remove_from_group("j.smith", "Bloomberg Terminal Users")
        assert "Bloomberg Terminal Users" not in result["groups"]

    def test_audit_log_records_actions(self):
        self.prov.create_user("j.smith", "Jane Smith", "Technology")
        self.prov.reset_password("j.smith")
        log = self.prov.get_audit_log()
        actions = [entry["action"] for entry in log]
        assert "create_user" in actions
        assert "reset_password" in actions

    def test_bulk_provision_returns_results(self):
        users = [
            {"username": "a.jones", "display_name": "Alice Jones", "department": "Risk Management"},
            {"username": "b.wong", "display_name": "Bob Wong", "department": "Technology"},
        ]
        results = self.prov.bulk_provision(users)
        successes = [r for r in results if r["status"] == "success"]
        assert len(successes) == 2

    def test_bulk_provision_captures_errors(self):
        users = [
            {"username": "a.jones", "display_name": "Alice Jones", "department": "Invalid Dept"},
        ]
        results = self.prov.bulk_provision(users)
        errors = [r for r in results if r["status"] == "error"]
        assert len(errors) == 1
