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

## Sending real email

SafeDeal emails sign-in codes, sign-up verification codes and password-reset
links. By default these are **not sent**: Django's console backend prints
each email in the `runserver` terminal, which is enough for development.
Copy the code from there.

To send real email, point Django at an SMTP service. Nothing in the code
changes — only environment variables (`config/settings.py` reads them).

### 1. Choose a provider

Any service that offers **SMTP** works: transactional email services (for
example Brevo, Mailgun, Amazon SES, Postmark or Resend) or, for testing only,
a personal Gmail account with an
[app password](https://support.google.com/accounts/answer/185833).
Compare current prices, sending limits and where each provider stores data
before choosing. A personal mailbox is fine to try things out, but not for
real users: it has low daily limits and codes may land in spam.

### 2. Set the variables

In `.env` locally, or in the Render service's environment variables:

| Variable | Example | Notes |
|----------|---------|-------|
| `EMAIL_BACKEND` | `django.core.mail.backends.smtp.EmailBackend` | Switches from console to real sending |
| `EMAIL_HOST` | `smtp.your-provider.com` | From the provider's SMTP settings page |
| `EMAIL_PORT` | `587` | Use 587 with TLS (port 465 / SSL is not configured) |
| `EMAIL_USE_TLS` | `True` | |
| `EMAIL_HOST_USER` | from the provider | Often an SMTP login or `apikey`, not your email |
| `EMAIL_HOST_PASSWORD` | from the provider | An SMTP key or app password — **never** commit it |
| `DEFAULT_FROM_EMAIL` | `SafeDeal <no-reply@yourdomain.co.ke>` | Must be an address or domain the provider has verified |

Restart Django after changing `.env`.

### 3. Send a test email

```bash
.venv/bin/python manage.py sendtestemail you@example.com
```

If it arrives, sign up with a real address and check the code arrives too.
If it fails, the error in the terminal names the problem (wrong password,
blocked port, unverified sender).

### 4. Keep codes out of spam (before real users)

Send from **your own domain**, not a free mailbox, and add the DNS records
your provider gives you at your domain registrar:

- **SPF** — lists the servers allowed to send for your domain.
- **DKIM** — signs each email so inboxes can check it was not altered.
- **DMARC** — tells inboxes what to do with mail that fails SPF/DKIM
  (start with `p=none` to monitor).

The provider's dashboard shows when each record is verified.

### Things to know

- If sending fails, the request fails with an error rather than pretending
  a code was sent; a failed sign-up is undone completely, so the person can
  simply try again. The cause is written to the server log.
- Codes expire after 5 minutes, and you can ask for a new one after 60
  seconds (see `OTP_*` in `config/settings.py`), so slow email delivery
  shows up quickly.
- Email addresses are personal data: the provider processes them on
  SafeDeal's behalf, so check its data-processing terms.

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
