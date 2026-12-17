# DeskFlow

[![ci](https://github.com/prathmeshpandya/DeskFlow/actions/workflows/ci.yml/badge.svg)](https://github.com/prathmeshpandya/DeskFlow/actions/workflows/ci.yml)

DeskFlow is an IT service desk that several companies can share. Each company (a tenant) has
its own users and tickets and can't see anyone else's. Employees open tickets, IT agents work
on them, and each ticket gets a response and a resolution deadline from its company's SLA.

The backend is Django 6.1 with Django REST Framework (JWT login, OpenAPI docs) on PostgreSQL 17,
using Python 3.12 and uv. The frontend is Next.js 16 with TypeScript and Tailwind CSS, and its API
types are generated from the backend's OpenAPI schema.

## Running it locally

You need Docker Desktop (running), uv and Node.js 20 or newer.

```bash
cp .env.example .env                      # then set a password and a secret key in .env
docker compose up -d                      # start PostgreSQL and Mailpit
cd backend
uv sync                                   # create .venv and install packages
uv run python manage.py migrate           # create the tables
uv run python manage.py seed_demo         # 2 demo companies, users and tickets
uv run python manage.py runserver         # http://127.0.0.1:8000/api/docs/
```

Then, in a second terminal, start the frontend:

```bash
cd frontend
npm install
npm run dev                               # http://localhost:3000
```

Open http://localhost:3000 (not 127.0.0.1: the dev server only serves its scripts to
localhost) and log in as `acme-alice` (a requester) or `acme-agent-1` (an agent).

The API docs are at `/api/docs/` on port 8000. Emails sent in development are caught by Mailpit
and shown at http://localhost:8025. The Django admin is at `/admin/`; log in there as `platform-admin`. The demo passwords are in
`backend/tickets/management/commands/seed_demo.py`. That command only runs when
`DJANGO_DEBUG=true`, so the demo accounts never end up on a real server.

## Data model

```
Tenant (a customer company)
 ├── User        username, role: admin | agent | requester
 ├── SLAPolicy   per priority: minutes to first response, minutes to resolution
 └── Ticket      number (per tenant: #1, #2, ...), title, status, priority,
     │           requester → User, assignee → User (agents/admins only),
     │           first_response_due, resolution_due   (set from the SLA policy on creation)
     │           first_responded_at, resolved_at      (when they actually happened)
     └── Comment author, body, is_internal (internal notes are hidden from requesters)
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

## API

All endpoints are under `/api/`. Log in with `POST /api/auth/token/` (username and password) to
get an access token, then send it as `Authorization: Bearer <token>`. Access tokens last 15
minutes; `POST /api/auth/token/refresh/` gives a new one.

| Endpoint | What it does |
|---|---|
| `GET /api/me/` | the logged-in user, company and role |
| `GET, POST /api/tickets/` | list tickets (filters: `status`, `priority`, `assignee=me\|none\|<id>`, `search`) or open one |
| `GET, PATCH /api/tickets/<number>/` | read or change a ticket |
| `GET, POST /api/tickets/<number>/comments/` | read or add replies and internal notes |
| `GET /api/users/` | colleagues, for picking an assignee (agents and admins) |
| `GET, POST, PATCH, DELETE /api/sla-policies/<priority>/` | SLA rules (agents read, admins change) |

Tickets are addressed by their company number, so `/api/tickets/3/` is your company's #3. A
ticket you can't see returns 404, which doesn't reveal whether it exists. Tickets can't be
deleted, only closed.

Each ticket shows two SLA states, `first_response_sla` and `resolution_sla`: `on_track`, `met`,
`breached`, or `no_sla` when the company has no policy for that priority. An agent's first
public reply counts as the first response (internal notes don't). Resolving or closing a ticket
stops the resolution clock, and reopening it starts the clock again.

## Frontend

`/tickets` is a Kanban board with one column per status. Agents and admins drag a card to another
column to change its status; the card moves straight away, and goes back with a message if the
API refuses. Requesters see the same board with only their own tickets and can't drag. The
filters (search, priority, assignee) are part of the URL, so a filtered board can be bookmarked.

`/tickets/<number>` shows a ticket, its SLA deadlines and the conversation. Agents and admins can
reply, write internal notes (highlighted, and never sent to requesters), and change the status,
priority and assignee. Requesters can reply and edit their ticket's title and description.
`/tickets/new` opens a ticket.

Changes go through Server Actions in `src/app/(app)/tickets/actions.ts`: functions that the forms
and the board call directly, which run on the Next.js server and call the API with the user's
token. They don't decide what's allowed; the API checks the login, company and role every time.

The browser only talks to Next.js. Next.js talks to Django on the server, so the API's login
tokens never reach page JavaScript:

```
browser ──► Next.js (localhost:3000) ──► Django API (127.0.0.1:8000)
            /auth/login  stores the tokens in httpOnly cookies
            proxy.ts     refreshes the access token before a page renders
            pages        call the API with the token from the cookie
```

- `POST /auth/login` asks Django for tokens and stores them in httpOnly cookies. It accepts
  the form's JSON request, and also a plain form post if JavaScript didn't load, so the
  password is never sent in a URL. `POST /auth/logout` deletes the cookies.
- `src/proxy.ts` runs before every page. It sends visitors without a login to `/login`, and
  when the 15-minute access token has expired it gets a new one with the refresh token.
- `src/api/schema.d.ts` holds the API's TypeScript types. After changing the API, regenerate
  them with `npm run gen:api` (needs `uv`, but not a running server). API calls are then
  checked by TypeScript: `api.GET("/api/tickets/")` knows the URL, the parameters and the
  shape of every ticket.

## Notifications and live updates

Email is sent for three events:

| Event | Who gets an email |
|---|---|
| New ticket | the company's agents and admins, plus a confirmation to the requester |
| Public reply | from staff: the requester. From the requester: the assignee, or all agents and admins if nobody is assigned |
| Assignment | the new assignee, unless they assigned the ticket to themselves |

Internal notes never send email, and nobody is emailed about their own action. Emails are
queued with `transaction.on_commit`, so they only go out once the change is saved, and a mail
server problem is logged without failing the request. The rules are in
`backend/tickets/notifications.py` and the text and HTML templates in
`backend/tickets/templates/tickets/email/`.

Open pages update by themselves. Every 10 seconds, while the tab is visible, the page asks
`/live/version` for a fingerprint of the tickets and comments the user can see (from
`GET /api/tickets/changes/`) and reloads its data only if that changed. The dot next to the
user's name shows whether this is working.

## Tests

The tests need the database container running (`docker compose up -d`).

```bash
cd backend
uv run pytest              # 71 API, permission, email and seed tests

cd frontend
npm test                   # unit tests of small helper functions (Vitest)
npx playwright install chromium   # once: the browser Playwright drives
npm run test:e2e           # end-to-end tests in a real browser (Playwright)
```

The backend tests use a separate `test_deskflow` database. The end-to-end tests start Django and
Next.js themselves and reset the demo data first, so they log in as the demo users, drag cards,
post replies and check what each role can see.

GitHub Actions runs all of this on every push (`.github/workflows/ci.yml`), plus Django's
production settings check and a production build of the frontend.

## Deploying

The live setup uses three free services:

| Part | Service | Config |
|---|---|---|
| Database | Neon (PostgreSQL) | its connection string goes into `DATABASE_URL` |
| API | Render, from `backend/Dockerfile` | `render.yaml` |
| Frontend | Vercel | root directory `frontend`, environment variable `DJANGO_API_URL` |

1. Neon: create a project and copy its connection string (`postgresql://…?sslmode=require`).
2. Render: New → Blueprint → this repository. Fill in `DATABASE_URL`, a demo password
   (`DESKFLOW_DEMO_PASSWORD`, 10+ characters), and for now `FRONTEND_URL` and
   `DJANGO_CSRF_TRUSTED_ORIGINS` can be placeholders. On start the API applies migrations and
   loads the demo data.
3. Vercel: import the repository, set the root directory to `frontend` and
   `DJANGO_API_URL` to the Render URL.
4. Back in Render, set `FRONTEND_URL` to the Vercel URL and `DJANGO_CSRF_TRUSTED_ORIGINS` to the
   Render URL.

In production, `DEBUG` is off, HTTPS is enforced, the admin's files are served by WhiteNoise, and
emails are written to the API's log instead of being sent. The demo data is only loaded because
`DESKFLOW_ALLOW_DEMO_SEED=true`; it uses its own password and never creates a Django admin
account. Render's free plan sleeps after 15 minutes without requests, so the first page after a
pause takes about a minute.

## Project structure

```
docker-compose.yml     PostgreSQL 17 and Mailpit for local development
render.yaml            the API's Render settings
.github/workflows/     CI: backend tests, frontend checks and end-to-end tests
.env.example           settings template; copy to .env (never committed)
backend/
  pyproject.toml, uv.lock   Python packages
  manage.py                 Django's command-line entry point
  Dockerfile, start.sh      the production image: migrate, optional demo data, gunicorn
  config/settings.py        settings; reads .env
  config/urls.py            all URLs, including the API routes; views.py has /api/health/
  tenants/                  Tenant model, TenantScopedQuerySet (visible_to)
  accounts/                 User model, permissions.py (role rules), the /me and /users views
  tickets/                  SLAPolicy, Ticket and Comment models, their serializers and views,
                            notifications.py and the email templates
    management/commands/seed_demo.py   demo data
  conftest.py               shared test data (two companies with users and tickets)
  */tests.py, test_api.py   tests (rules, and the API over HTTP)
frontend/
  package.json              npm packages and scripts (dev, build, typecheck, test, test:e2e, gen:api)
  e2e/                      Playwright end-to-end tests
  vitest.config.mts, playwright.config.ts   test settings
  next.config.ts            Next.js settings ("/" redirects to /tickets)
  src/proxy.ts              login check and token refresh before every page
  src/api/                  openapi.yaml + schema.d.ts (generated), client.ts, server.ts
  src/lib/auth.ts           getting, storing and refreshing tokens
  src/app/login/            the login page
  src/app/auth/             login and logout route handlers
  src/app/(app)/            logged-in pages: the app shell (layout.tsx), error page
    tickets/page.tsx          the board (filters + kanban-board.tsx)
    tickets/[number]/         one ticket
    tickets/new/              the new-ticket page
    tickets/actions.ts        Server Actions: move, update, reply, create
    tickets/forms.tsx         the forms that call them
  src/lib/ticket-meta.ts    statuses, priorities and labels (shared by server and browser)
  src/app/live/version/     the fingerprint the browser polls for live updates
  src/components/           badges.tsx (labels), live-updates.tsx (polling)
```
