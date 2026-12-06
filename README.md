# SafeDeal

**Your Money Is Safe Until Your Deal Is Done.**

SafeDeal is a web-based escrow and transaction-tracking platform that protects
buyers and sellers in online deals. Payments in this version are **simulated**;
no real money is held.

## Architecture: a monolith

One Django project is the whole application:

| URL        | Served by                                  |
|------------|--------------------------------------------|
| `/api/…`   | Django REST Framework (JSON API)           |
| `/admin/…` | Django admin (staff, dispute review)       |
| `/static/…`| Built React assets + Django static files   |
| everything else | The React single-page app (`index.html`), routed by React Router |

The React source lives in `frontend/`. In production it is built once
(`npm run build`) into `frontend/dist/`, and Django serves it. There is one
codebase, one server process, one deployment, and one origin — so
authentication uses Django's secure session cookies and CSRF protection, and
CORS is not needed.

```
SafeDeal/
├── manage.py
├── requirements.txt
├── .env.example            # template for environment variables (no secrets)
├── config/                 # Django project: settings, root URLs, SPA view
├── apps/                   # Django domain apps
│   ├── accounts/           # custom User (email login), auth, profiles
│   ├── transactions/       # deals, state machine, audit trail
│   ├── payments/           # simulated escrow; provider-ready (e.g. M-Pesa)
│   ├── shipments/          # dispatch, courier, tracking, delivery
│   ├── disputes/           # disputes, evidence, admin review
│   └── notifications/      # in-app notifications (email/SMS later)
├── templates/              # Django templates (fallback pages)
└── frontend/               # React + Vite source
    ├── index.html
    ├── vite.config.js      # dev proxy to Django, build base /static/
    └── src/
        ├── api/            # Axios client (CSRF + session cookie)
        ├── components/     # reusable UI (Navbar, StatusBadge, …)
        ├── context/        # AuthContext, …
        ├── pages/          # route-level pages
        └── styles/         # design tokens (theme.css)
```

## Prerequisites

- Python 3.12+
- Node.js 20+ and npm
- PostgreSQL 16+

## Setup

```bash
# Backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env        # then edit values
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser

# Frontend
cd frontend && npm install
```

## Running in development

Two terminals:

```bash
.venv/bin/python manage.py runserver        # Django on :8000
```

```bash
cd frontend && npm run dev                  # Vite on :5173, proxies /api to Django
```

Open http://localhost:5173.

## Running as the single production-style app

```bash
cd frontend && npm run build && cd ..
.venv/bin/python manage.py runserver
```

Open http://localhost:8000 — Django serves the API and the React app together.

## Deployment (Render)

The repository deploys as a single Docker image (`Dockerfile`): stage one
builds the React app, stage two installs Django, collects static files
(served by WhiteNoise) and runs Gunicorn. `bin/start.sh` applies migrations
on every start, then launches the server.

**Render** — New → Blueprint → select the repository. `render.yaml` creates
the web service and a PostgreSQL database and wires `DATABASE_URL`. Set
`SITE_URL` to the service URL (e.g. `https://safedeal.onrender.com`).

After the first deploy, create an admin account from the platform's shell:

```bash
python manage.py createsuperuser
```

## Tests

```bash
.venv/bin/python manage.py test
```
