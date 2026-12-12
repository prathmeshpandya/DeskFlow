# DeskFlow

A multi-tenant IT service desk: one app serves many companies (tenants), and each company sees
only its own users and tickets. Employees open tickets, IT agents work on them, and every ticket
gets deadlines from its company's SLA (service-level agreement).

**Stack:** Django 6.1 + Django REST Framework, PostgreSQL 17 (Docker), Python 3.12 + uv.
Coming later: Next.js + TypeScript frontend with a typed API client.

## Progress
- [x] **Day 1:** Project setup, PostgreSQL in Docker, models (Tenant, User, SLA policy, Ticket), admin, demo data
- [ ] Day 2: Tenant isolation + role-based access (admin / agent / requester), with tests
- [ ] Day 3: Ticket REST API + SLA timers
- [ ] Day 4: Next.js app shell + typed API client
- [ ] Day 5: Ticket board UI
- [ ] Day 6: Live updates, email notifications
- [ ] Day 7: Tests, deploy

## Run it
Needs Docker Desktop (running) and uv.
```bash
cp .env.example .env                      # then set a password and a secret key in .env
docker compose up -d                      # start PostgreSQL
cd backend
uv sync                                   # create .venv and install packages
uv run python manage.py migrate           # create the tables
uv run python manage.py seed_demo         # 2 demo companies, users and tickets
uv run python manage.py runserver         # http://127.0.0.1:8000/admin/
```
Log in to the admin as `platform-admin`. All demo passwords are in
`backend/tickets/management/commands/seed_demo.py` (local development only: the command refuses
to run unless `DJANGO_DEBUG=true`).

## Data model
```
Tenant (a customer company)
 ├── User        username, role: admin | agent | requester
 ├── SLAPolicy   per priority: minutes to first response, minutes to resolution
 └── Ticket      number (per tenant: #1, #2, ...), title, status, priority,
                 requester → User, assignee → User (agents/admins only),
                 first_response_due, resolution_due   (set from the SLA policy on creation)
```
- **Shared tables + tenant column:** every row stores its tenant, and every query will be
  filtered by the logged-in user's tenant (Day 2). This is how most SaaS apps do multi-tenancy.
- **Per-tenant ticket numbers:** each company counts from #1. Creating a ticket locks the
  tenant's row (`select_for_update`), so two tickets created at the same moment can't get the
  same number.
- **Same-tenant rule:** a ticket's requester and assignee must belong to the ticket's company,
  and only agents and admins can be assigned.

## Project structure
```
docker-compose.yml     PostgreSQL 17 for local development
.env.example           settings template; copy to .env (never committed)
backend/
  pyproject.toml, uv.lock   Python packages
  manage.py                 Django's command-line entry point
  config/                   project settings (settings.py reads .env) and URLs
  tenants/                  Tenant model
  accounts/                 custom User model (tenant + role)
  tickets/                  SLAPolicy and Ticket models
    management/commands/seed_demo.py   demo data
```
