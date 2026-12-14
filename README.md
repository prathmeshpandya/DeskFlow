# DeskFlow

DeskFlow is an IT service desk that several companies can share. Each company (a tenant) has
its own users and tickets and can't see anyone else's. Employees open tickets, IT agents work
on them, and each ticket gets a response and a resolution deadline from its company's SLA.

Built with Django 6.1, Django REST Framework, PostgreSQL 17 (in Docker), Python 3.12 and uv.
A Next.js + TypeScript frontend will be added later.

## Running it locally

You need Docker Desktop (running) and uv.

```bash
cp .env.example .env                      # then set a password and a secret key in .env
docker compose up -d                      # start PostgreSQL
cd backend
uv sync                                   # create .venv and install packages
uv run python manage.py migrate           # create the tables
uv run python manage.py seed_demo         # 2 demo companies, users and tickets
uv run python manage.py runserver         # http://127.0.0.1:8000/admin/
```

Log in to the admin as `platform-admin`. The demo passwords are in
`backend/tickets/management/commands/seed_demo.py`. That command only runs when
`DJANGO_DEBUG=true`, so the demo accounts never end up on a real server.

## Data model

```
Tenant (a customer company)
 ├── User        username, role: admin | agent | requester
 ├── SLAPolicy   per priority: minutes to first response, minutes to resolution
 └── Ticket      number (per tenant: #1, #2, ...), title, status, priority,
                 requester → User, assignee → User (agents/admins only),
                 first_response_due, resolution_due   (set from the SLA policy on creation)
```

All companies share the same tables, and every row stores which tenant it belongs to.

Ticket numbers start at #1 for each company. When a ticket is created, the tenant's row is
locked (`select_for_update`) so two tickets created at the same time can't get the same number.

A ticket's requester and assignee have to belong to the ticket's company, and only agents and
admins can be assigned.

## Who can see and do what

Code that serves a user always starts from `Model.objects.visible_to(user)`, which only returns
rows from that user's company. On top of that, each role gets different rights:

| Role | Sees | Can change |
|---|---|---|
| Requester | only the tickets they opened | title and description of their own tickets |
| Agent | all of their company's tickets | also status, priority and assignee |
| Admin | same as agent | same as agent, plus users and SLA policies |

Platform superusers have no company. They use the Django admin and see nothing through
`visible_to`. The rules are in `backend/accounts/permissions.py`.

## Tests

```bash
cd backend
uv run pytest
```

The tests need the PostgreSQL container running. They use a separate `test_deskflow` database,
so your demo data isn't touched.

## Project structure

```
docker-compose.yml     PostgreSQL 17 for local development
.env.example           settings template; copy to .env (never committed)
backend/
  pyproject.toml, uv.lock   Python packages
  manage.py                 Django's command-line entry point
  config/                   project settings (settings.py reads .env) and URLs
  tenants/                  Tenant model
  accounts/                 custom User model (tenant + role), permissions.py (role rules)
  tickets/                  SLAPolicy and Ticket models
    management/commands/seed_demo.py   demo data
  conftest.py               shared test data (two companies with users and tickets)
  */tests.py                tests for each app
```
