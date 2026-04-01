# insight-service-desk-poc

**Financial Services Service Desk Toolkit** — ITIL-aligned incident management, Active Directory automation, SLA reporting dashboard, and asset management for investment firm environments.

Built to demonstrate service desk engineering skills relevant to Insight Investment's Windows 11 / VDI / Active Directory / ServiceNow platform.

---

## Features

| Module | Description |
|--------|-------------|
| `incident_manager.py` | ITIL-aligned incident lifecycle management — log, triage, escalate, resolve, close |
| `ad_provisioning.py` | Active Directory & Entra ID user provisioning automation (PowerShell-backed Python wrappers) |
| `sla_dashboard.py` | SLA compliance reporting dashboard — ticket volume, resolution time, breach analysis |

---

## Tech Stack

- **Python 3.10+**
- **Active Directory / Microsoft Entra ID** (PowerShell integration)
- **ServiceNow** (simulated ITSM backend)
- **Windows 11 / VDI** (Ivanti/FSLogix environment context)
- **Microsoft 365** (Exchange Online, Teams, Outlook)
- **ITIL** framework (Incident, Request, Problem Management)

---

## Installation

```bash
git clone https://github.com/nivedithac01/insight-service-desk-poc.git
cd insight-service-desk-poc
pip install -r requirements.txt
```

---

## Usage

### Incident Management
```python
from incident_manager import IncidentManager

mgr = IncidentManager()
ticket = mgr.log_incident(
    title="VDI profile not loading",
    category="Desktop/VDI",
    priority="High",
    user="j.smith@insightinvestment.com"
)
mgr.triage(ticket["id"])
mgr.escalate(ticket["id"], to_line=2, reason="FSLogix container corruption")
mgr.resolve(ticket["id"], resolution="Rebuilt FSLogix profile container")
```

### AD Provisioning
```python
from ad_provisioning import ADProvisioner

provisioner = ADProvisioner()
result = provisioner.create_user(
    username="j.smith",
    display_name="Jane Smith",
    department="Fixed Income",
    groups=["All Staff", "Trading Floor", "VPN Users"]
)
print(result)
```

### SLA Dashboard
```python
from sla_dashboard import SLADashboard

dash = SLADashboard()
dash.load_tickets("sample_tickets.json")
report = dash.generate_report(period="weekly")
dash.print_summary(report)
```

---

## Running Tests

```bash
python -m pytest tests/ -v
```

---

## Project Structure

```
insight-service-desk-poc/
├── incident_manager.py      # ITIL incident lifecycle management
├── ad_provisioning.py       # Active Directory / Entra ID automation
├── sla_dashboard.py         # SLA reporting dashboard
├── tests/
│   ├── test_incident_manager.py
│   ├── test_ad_provisioning.py
│   └── test_sla_dashboard.py
├── requirements.txt
├── .gitignore
└── README.md
```

---

## About

Developed as a proof-of-concept for service desk engineering in asset management environments. Demonstrates ITIL incident management discipline, identity and access management automation, and data-driven SLA compliance reporting — aligned to Insight Investment's service desk platform.

**Author:** Niveditha Cherukuri | [GitHub](https://github.com/nivedithac01) | [LinkedIn](https://www.linkedin.com/in/niveditha-cherukuri-8440033b5)
