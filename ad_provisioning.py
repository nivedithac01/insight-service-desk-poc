"""
ad_provisioning.py
------------------
Active Directory and Microsoft Entra ID user provisioning automation.

Simulates the provisioning workflows used in Windows/AD environments:
  - Create user accounts with department, OU, and group assignments
  - Disable/offboard user accounts
  - Reset passwords and MFA (Microsoft Authenticator)
  - Bulk provisioning from CSV

In production environments this integrates with PowerShell via subprocess
(using AD module or MS Graph API). This module provides the Python
orchestration layer with full input validation and audit logging.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Optional


# Simulated OU structure (investment firm typical)
ORG_UNITS = {
    "Fixed Income",
    "Equities",
    "Risk Management",
    "Technology",
    "Operations",
    "Compliance",
    "HR",
    "Finance",
    "Executive",
}

# Standard security groups
DEFAULT_GROUPS = {"All Staff", "VPN Users", "M365 Licenced"}

GROUP_CATALOGUE = {
    "All Staff", "VPN Users", "M365 Licenced",
    "Trading Floor", "Bloomberg Terminal Users",
    "Fixed Income Team", "Risk Analysts", "Portfolio Managers",
    "ServiceDesk Agents", "IT Admin", "Domain Admins",
    "SharePoint Contributors", "Teams Meeting Rooms",
}


def _validate_username(username: str) -> None:
    if not re.match(r'^[a-zA-Z0-9._-]{2,20}$', username):
        raise ValueError(
            f"Invalid username '{username}'. Must be 2-20 alphanumeric chars, dots, hyphens, or underscores."
        )


def _validate_email(email: str) -> None:
    if not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email):
        raise ValueError(f"Invalid email format: '{email}'")


class ADProvisioner:
    """
    Simulates Active Directory and Microsoft Entra ID provisioning operations.

    Designed for Windows 11 / Entra ID hybrid environments as found in
    asset management firms. Provides audit trails for all operations.

    Usage:
        provisioner = ADProvisioner(domain="insightinvestment.com")
        result = provisioner.create_user(
            username="j.smith",
            display_name="Jane Smith",
            department="Fixed Income",
            groups=["All Staff", "VPN Users", "Trading Floor"]
        )
    """

    def __init__(self, domain: str = "insightinvestment.com") -> None:
        self.domain = domain
        self._users: dict[str, dict] = {}
        self._audit_log: list[dict] = []

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def create_user(
        self,
        username: str,
        display_name: str,
        department: str,
        groups: Optional[list[str]] = None,
        job_title: str = "",
        manager: str = "",
    ) -> dict:
        """
        Provision a new user account in Active Directory and Entra ID.

        Args:
            username:     sAMAccountName (e.g. "j.smith")
            display_name: Full name for display (e.g. "Jane Smith")
            department:   Business unit / OU (must be in ORG_UNITS)
            groups:       Security groups to add (default: All Staff, VPN Users, M365 Licenced)
            job_title:    User's job title
            manager:      Manager's username

        Returns:
            dict with created account details and temporary password
        """
        _validate_username(username)
        if department not in ORG_UNITS:
            raise ValueError(
                f"Unknown department '{department}'. "
                f"Valid departments: {sorted(ORG_UNITS)}"
            )
        if username in self._users:
            raise ValueError(f"User '{username}' already exists")

        # Merge groups
        assigned_groups = list(DEFAULT_GROUPS)
        if groups:
            for g in groups:
                if g not in GROUP_CATALOGUE:
                    raise ValueError(f"Group '{g}' not in group catalogue")
                if g not in assigned_groups:
                    assigned_groups.append(g)

        temp_password = f"Insight{uuid.uuid4().hex[:6].upper()}!"
        email = f"{username}@{self.domain}"
        upn = email  # User Principal Name (Entra ID)

        user = {
            "id": str(uuid.uuid4()),
            "username": username,
            "display_name": display_name,
            "email": email,
            "upn": upn,
            "department": department,
            "job_title": job_title,
            "manager": manager,
            "groups": assigned_groups,
            "ou": f"OU={department},DC=insightinvestment,DC=com",
            "enabled": True,
            "mfa_enrolled": False,
            "temp_password": temp_password,
            "password_must_change": True,
            "created_at": datetime.utcnow().isoformat(),
        }
        self._users[username] = user
        self._audit("create_user", username, f"Provisioned user '{display_name}' in {department}. Groups: {assigned_groups}")
        return user

    def disable_user(self, username: str, reason: str = "Offboarding") -> dict:
        """Disable a user account (offboarding / leaver process)."""
        user = self._get_user(username)
        if not user["enabled"]:
            raise ValueError(f"User '{username}' is already disabled")
        user["enabled"] = False
        user["disabled_at"] = datetime.utcnow().isoformat()
        user["disabled_reason"] = reason
        # Remove all groups except default audit group
        user["groups"] = ["Disabled Accounts"]
        self._audit("disable_user", username, f"Account disabled. Reason: {reason}")
        return user

    def reset_password(self, username: str, require_change: bool = True) -> dict:
        """Reset a user's password and generate a new temporary credential."""
        user = self._get_user(username)
        new_password = f"Reset{uuid.uuid4().hex[:6].upper()}!"
        user["temp_password"] = new_password
        user["password_must_change"] = require_change
        self._audit("reset_password", username, "Password reset issued.")
        return {
            "username": username,
            "new_temp_password": new_password,
            "must_change_on_login": require_change,
            "reset_at": datetime.utcnow().isoformat(),
        }

    def reset_mfa(self, username: str) -> dict:
        """
        Reset Microsoft Authenticator MFA registration for a user.
        In production, calls MS Graph API: DELETE /users/{id}/authentication/methods
        """
        user = self._get_user(username)
        user["mfa_enrolled"] = False
        user["mfa_reset_at"] = datetime.utcnow().isoformat()
        self._audit("reset_mfa", username, "Microsoft Authenticator MFA cleared. User must re-register.")
        return {
            "username": username,
            "mfa_cleared": True,
            "next_step": "User must re-register Microsoft Authenticator on next login",
            "reset_at": user["mfa_reset_at"],
        }

    def enrol_mfa(self, username: str) -> dict:
        """Mark a user's MFA as enrolled after registration."""
        user = self._get_user(username)
        user["mfa_enrolled"] = True
        user["mfa_enrolled_at"] = datetime.utcnow().isoformat()
        self._audit("enrol_mfa", username, "Microsoft Authenticator MFA enrolled.")
        return {"username": username, "mfa_enrolled": True}

    def add_to_group(self, username: str, group: str) -> dict:
        """Add a user to a security or distribution group."""
        user = self._get_user(username)
        if group not in GROUP_CATALOGUE:
            raise ValueError(f"Group '{group}' not in group catalogue")
        if group in user["groups"]:
            raise ValueError(f"User '{username}' is already in group '{group}'")
        user["groups"].append(group)
        self._audit("add_to_group", username, f"Added to group '{group}'")
        return {"username": username, "groups": user["groups"]}

    def remove_from_group(self, username: str, group: str) -> dict:
        """Remove a user from a security group."""
        user = self._get_user(username)
        if group not in user["groups"]:
            raise ValueError(f"User '{username}' is not in group '{group}'")
        user["groups"].remove(group)
        self._audit("remove_from_group", username, f"Removed from group '{group}'")
        return {"username": username, "groups": user["groups"]}

    def get_user(self, username: str) -> dict:
        """Return user account details."""
        return self._get_user(username).copy()

    def bulk_provision(self, users: list[dict]) -> list[dict]:
        """
        Provision multiple users from a list of dicts.
        Each dict must have: username, display_name, department.
        Optional: groups, job_title, manager.
        """
        results = []
        errors = []
        for u in users:
            try:
                result = self.create_user(
                    username=u["username"],
                    display_name=u["display_name"],
                    department=u["department"],
                    groups=u.get("groups"),
                    job_title=u.get("job_title", ""),
                    manager=u.get("manager", ""),
                )
                results.append({"status": "success", "user": result})
            except (ValueError, KeyError) as e:
                errors.append({"status": "error", "input": u, "error": str(e)})
        return results + errors

    def get_audit_log(self) -> list[dict]:
        """Return the full audit log of all provisioning operations."""
        return list(self._audit_log)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get_user(self, username: str) -> dict:
        user = self._users.get(username)
        if user is None:
            raise KeyError(f"User '{username}' not found")
        return user

    def _audit(self, action: str, username: str, note: str) -> None:
        self._audit_log.append({
            "timestamp": datetime.utcnow().isoformat(),
            "action": action,
            "username": username,
            "note": note,
        })
