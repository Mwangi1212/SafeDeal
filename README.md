# SafeDeal

**Your Money Is Safe Until Your Deal Is Done.**

SafeDeal is a web-based escrow and transaction-tracking platform that protects
buyers and sellers in online deals. Buyers pay with M-Pesa (Safaricom's
Daraja API); the money is held until the buyer confirms delivery, then
released to the seller's SafeDeal wallet, from which they withdraw to their
M-Pesa number. Until real M-Pesa credentials are set, the app runs in
**test mode** and no real money moves (see "M-Pesa payments").

What's in it: email + code sign-in and "Continue with Google"; buyer, seller
and agent accounts; deals with secure seller invitations sent by email; a
0.5% fee paid by the buyer; M-Pesa payments; a step-by-step deal progress
tracker; delivery tracking; disputes; a wallet with a permanent ledger (and
a balance you can hide); personal share and invite links; cancellation
emails; notifications and history. All messages to users go by email.

## Architecture: a monolith

One Django project is the whole application:

| URL        | Served by                                  |
|------------|--------------------------------------------|
| `/api/…`   | Django REST Framework (JSON API)           |
| `/admin/…` | Django admin (superusers only: disputes, refunds, reversals) |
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
│   ├── accounts/           # custom User (email login), Google sign-in, profiles
│   ├── transactions/       # deals, seller invitations, state machine, timeline, share links
│   ├── payments/           # M-Pesa Daraja (STK Push, B2C) + test mode
│   ├── wallet/             # double-entry ledger, balances, withdrawals
│   ├── shipments/          # dispatch, courier, tracking, delivery
│   ├── disputes/           # disputes, evidence, admin review
│   └── notifications/      # in-app notifications + emails (invitation, cancellation)
├── templates/              # Django templates (fallback pages)
└── frontend/               # React + Vite source
    ├── index.html
    ├── vite.config.js      # dev proxy to Django, build base /static/
    └── src/
        ├── api/            # Axios client (CSRF + session cookie)
        ├── components/     # reusable UI (Navbar, StatusBadge, …)
        ├── context/        # AuthContext, …
        ├── hooks/          # e.g. useHiddenBalance (hide/show balance)
        ├── pages/          # route-level pages
        └── styles/         # theme.css (design tokens), polish.css (shared look)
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

SafeDeal emails sign-in codes, sign-up verification codes, password-reset
links, seller invitations and "deal cancelled" notices. By default these are **not sent**: Django's console backend prints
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

### Email via Gmail API (no SMTP)

Render can block outbound SMTP ports. The Gmail API backend sends
over HTTPS instead, as a Gmail or Google Workspace account. It is set up once:

1. In [Google Cloud Console](https://console.cloud.google.com/) create (or
   pick) a project, then **APIs & Services → Library → Gmail API → Enable**.
2. **APIs & Services → OAuth consent screen** (Google Auth Platform):
   - Workspace account: choose **Internal**. No review is needed and tokens
     do not expire.
   - Personal @gmail.com: choose **External**, add yourself as a test user,
     then **Publish app** (set it to *In production*). While the app is in
     *Testing*, refresh tokens stop working after 7 days. An unverified app
     shows a warning screen during sign-in; this is fine for your own account.
   - Under **Data access**, add the scope `.../auth/gmail.send`.
3. **Clients → Create client → Application type: Desktop app**. Copy the
   client ID and secret into `.env` as `GMAIL_CLIENT_ID` and
   `GMAIL_CLIENT_SECRET`.
4. On your own computer, run:

   ```bash
   .venv/bin/python manage.py gmail_authorize --save-env
   ```

   A browser opens: sign in with the account SafeDeal should send from and
   allow "Send email on your behalf". The command writes `EMAIL_BACKEND`,
   `GMAIL_REFRESH_TOKEN` and `DEFAULT_FROM_EMAIL` into `.env` without
   showing the token. (Without `--save-env` it prints the three lines for
   you to copy instead.)
5. Restart the server and test locally with `sendtestemail` (step 3 above),
   then copy the same values from `.env` to the host (below).

#### Variables to add on Render

Render dashboard → the `safedeal` web service → **Environment**. Add all
five in one go and save; Render redeploys automatically. If `EMAIL_BACKEND`
is set but any `GMAIL_*` value is missing, the app refuses to start.

| Key | Value | Where it comes from |
|-----|-------|---------------------|
| `EMAIL_BACKEND` | `apps.notifications.email_backends.GmailAPIBackend` | Fixed value |
| `GMAIL_CLIENT_ID` | ends in `.apps.googleusercontent.com` | Step 3 |
| `GMAIL_CLIENT_SECRET` | starts with `GOCSPX-` | Step 3 |
| `GMAIL_REFRESH_TOKEN` | starts with `1//` | Step 4 (`gmail_authorize`) |
| `DEFAULT_FROM_EMAIL` | `SafeDeal <the-gmail-address-you-signed-in-with>` | Step 4 prints it |

These are secrets: enter them only in Render and in your local `.env`,
never in a committed file.

**Check it works:** after the redeploy, sign in to the app. The code
should arrive by email instead of appearing in the service's **Logs** tab.
If it doesn't, the Logs tab shows Google's error:

| Error in the logs | Fix |
|-------------------|-----|
| `invalid_grant` | Token revoked, password changed, or (personal Gmail) the app was left in *Testing* and the token expired after 7 days. Publish the app, run `gmail_authorize` again, replace `GMAIL_REFRESH_TOKEN`. |
| `invalid_client` | `GMAIL_CLIENT_ID` or `GMAIL_CLIENT_SECRET` is wrong, or has extra spaces. |
| `PERMISSION_DENIED` / `insufficient` scope | The `gmail.send` scope was not granted. Add it on the consent screen and run `gmail_authorize` again. |
| App won't start: `EMAIL_BACKEND is the Gmail API but these are not set` | One of the `GMAIL_*` variables is missing or blank. |

`DEFAULT_FROM_EMAIL` must be the authorised account, or a verified
*Send mail as* alias in Gmail settings, because Gmail rewrites other From
addresses. Gmail's limit is about 500 messages/day (personal) or 2,000/day
(Workspace). If the token is revoked or you change the account password,
the server log says `invalid_grant`. Run `gmail_authorize` again to fix it.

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

## Sign in with Google

"Continue with Google" is **on**: it appears on the login and sign-up pages
whenever `GOOGLE_CLIENT_ID` is set (locally in `.env`, and on Render in the
service's Environment). People can still sign up and log in with email,
password and emailed code; Google is an extra option. To set it up on a new
machine or a new deployment:

1. In Google Cloud (the same project as the Gmail API is fine) open
   **APIs & Services → OAuth consent screen** and fill it in, then
   **Credentials → Create credentials → OAuth client ID → Web application**.
2. Under **Authorised JavaScript origins** add every address you open the
   site from: `http://localhost:5173`, `http://localhost`, `http://localhost:8000`
   and your live URL (e.g. `https://safedeal.onrender.com`). No redirect URI is
   needed: the button uses a pop-up. Changes can take a few minutes to apply.
3. Put the **whole** client ID in `.env` (and in Render's environment):
   `GOOGLE_CLIENT_ID=1234567890-abc.apps.googleusercontent.com`. It is public,
   not a secret. Restart Django (on Render, saving the variable redeploys).

To switch Google sign-in off, remove `GOOGLE_CLIENT_ID`: the button
disappears and nothing else changes. Note that accounts created with Google
have no password (and "Forgot your password?" skips them), so those people
can only sign in while the button is on.

If the button doesn't work, open the browser console (F12) on the login page:

- *"The given origin is not allowed for the given client ID"* → step 2: the
  address in the browser's address bar is missing from the origins list.
- No button at all → the ID is missing or incomplete. A client ID always
  starts with a number and a dash; one copied without that part is refused
  by Google, so SafeDeal hides the button and logs an error.

How it behaves (apps/accounts/google.py):

- The server checks Google's signed token itself (signature, our client ID,
  expiry, Google-verified email); the browser is never trusted on its own.
- Signing in with Google **skips the emailed code**: Google has already checked
  the person. Staff accounts can't use Google (a staff session also opens the
  admin), so they keep password + code.
- An existing account with the same email is linked to Google automatically.
- Someone new picks their role and adds a phone number on `/register/google`;
  their account has no password and they always sign in with Google.

## Transactions (deals)

A deal is between one buyer and one seller. The buyer, the seller, or an
**agent** (a broker arranging the deal for both of them) creates it at
**New transaction** (fill in → review → confirm).

- **A buyer** fills in **Seller details**: the seller's name and email (no
  phone number needed). SafeDeal emails the seller a secure invitation link
  (`/deal/<token>`). The seller doesn't need to be signed in, or even have
  an account: opening the link signed out shows who invited them, the item
  and the price, then **Create a free account** (with "Seller" already
  chosen) or **Sign in**, and brings them back to the invitation. As soon
  as they confirm that email address (or sign up with Google using it), the
  deal also appears on their dashboard.
  Only an account signed in **with that email** can accept, once, before the
  link expires (`TRANSACTION_ACCEPT_HOURS`, 72 h by default). If the email
  already belongs to a seller account, the deal also appears on their
  dashboard straight away. The buyer sees the invitation's status (pending,
  accepted, declined, expired) on the deal page. Accounts are never created
  automatically, so there are no duplicates.
  The seller opens a welcoming invitation page that greets them by name,
  shows the item, price and dispatch time, explains in four steps what
  accepting means, and offers **Accept the deal** or **No thanks**. When a
  deal link is pasted into WhatsApp or similar, its preview never shows the
  item or price.
- **A seller** shares the invitation link with the buyer themselves.
- **An agent** gets two links: one for the buyer and one for the seller.

SafeDeal sends email only (no SMS). Emails go out after the change is
saved, and an `EmailLog` row stops the same email reaching the same address
twice (`apps/notifications/emails.py`): the seller's invitation, and a
"deal cancelled" email to everyone on the deal (and an invited seller) when
a deal is cancelled, declined or expires.

| Step | Who | Rule |
|------|-----|------|
| Create | Buyer, seller or agent | Price KES 10–1,000,000 in whole shillings; dispatch time 1–14 days; the buyer always pays the fee |
| Accept / decline | The other side (or both, for an agent's deal) | Matching account role, within 72 h; each link works once |
| Pay | Buyer, by M-Pesa | Within 48 h of acceptance; the money is held by SafeDeal |
| Dispatch | Seller | Within the agreed days; records courier, tracking number or handover. Missed → buyer refunded automatically |
| Delivered | Seller or buyer | Starts the buyer's 48 h inspection time |
| Confirm | Buyer | Releases the money to the seller. No answer within 48 h → released automatically |
| Dispute | Buyer or seller | Any time after payment and before completion; freezes the money until staff decide |
| Cancel | Creator before acceptance; anyone on the deal before payment | After payment, disputes replace cancelling |

Terms can't change after acceptance. Every step is written to the deal's
timeline, which can't be edited, and everyone on the deal sees it. The
rules live in `apps/transactions/services.py`; the page only shows the
buttons the server allows.

**Progress tracker:** every deal page shows where the deal is, in nine
stages: Deal created → Seller (or Buyer) invited → accepted → Payment
pending → Payment confirmed → Dispatched → Delivered → Buyer confirmed →
Completed. A cancelled, refunded or disputed deal shows a note saying where
it stopped. Dispatching never releases the money; only the buyer's
confirmation (or the end of the 48 h inspection time) does.

**Fee:** SafeDeal's fee is **0.5%**, always paid by the buyer on top of the
price (the seller receives the full price). The deal shows three lines:
**Price**, **SafeDeal fee (0.5%)** and **Total the buyer pays**. Change it with
`TRANSACTION_FEE_PERCENT` (an environment variable, or `config/settings.py`);
the frontend reads it from the API, so nothing else needs changing. Each
deal keeps the fee percentage it was created with. Fees are rounded to whole
shillings because M-Pesa has no cents. Limits and deadlines are the other
`TRANSACTION_*` settings.

**Deadlines** are applied the next time anyone opens the deal. To also
apply them to deals nobody opens, run this regularly (for example every 15
minutes from a cron job or a Render Cron Job):

```bash
python manage.py process_deadlines
```

### Personal links ("Share my link")

Sellers and agents have one personal link, `/pay/<code>`, on the **Share
my link** page (in the sidebar, just above **Log out**). The page shows the
link with **Copy** and share buttons (WhatsApp, Telegram, the phone's own
messages app, email, and on phones the system share sheet); they send only
the link, with no extra message. These open the user's own apps, so they
cost SafeDeal nothing. They post it once (WhatsApp status, Instagram bio,
Jiji or Marketplace listings) and it works for every buyer. A buyer who
opens it signs in or signs up, enters what they're buying and the price,
and that starts a protected deal:

- **Seller's link:** the deal goes straight to that seller, who reviews the
  terms and accepts or declines on the deal page. Nobody is bound until the
  seller accepts, and the buyer's money is held until delivery is confirmed.
- **Agent's link:** the buyer is already on the deal; the agent sends the
  seller their invitation link from the deal page.

Buyers don't need a link to buy: they can sign up and create deals
themselves. Instead, **buyers (and accounts without a role) get an invite
link**, `/join/<code>`, on the same page: a "your friend invited you to
SafeDeal" page that leads to a free sign-up. Whoever signs up through any
personal link is recorded as invited by its owner (`User.referred_by`).
Code: `apps/transactions/sharing.py`.

## Wallet and ledger

Every user has a **Wallet** (sidebar), with **Deposit** and **Withdraw**
buttons on the wallet card:

- **Deposit** adds money from M-Pesa: enter an amount (KES 10–150,000) and
  your M-Pesa number, approve the STK Push prompt on your phone, and the
  money lands in **Available**. A buyer can then pay a deal with **Pay from
  wallet** on the deal page (no prompt needed), or withdraw it again.
- **Withdraw** sends available money to your own registered M-Pesa number.

The same wallet card sits at the top of the **Dashboard**, the only place
on the dashboard that shows balances, with Deposit and Withdraw shortcuts.
It shows what matters for your role next to the available balance: a
**buyer** sees **Protected funds** (their payments held on deals), a
**seller** sees **Held for you** (money they'll receive once the buyer
confirms); an agent sees either only if they have some. The eye button hides the amounts (`KES ••••••`) and shows them
again; the choice is remembered on that device and applies on both pages.
The Wallet page shows the available balance,
protected funds, money held for them on deals they're selling, pending
releases and refunds, withdrawals in progress, totals (completed deals,
releases, refunds, deposits, fees paid, withdrawn) and the full history.

Code: `apps/wallet/`. There is **no balance field**: balances are added up
from a double-entry ledger (`Journal` + `LedgerEntry`), where each journal's
lines sum to zero and rows can never be edited or deleted. Staff can read
it in the admin under *Wallet and ledger*.

| Event | Ledger movement |
|-------|-----------------|
| Buyer's payment succeeds | *payment received* (M-Pesa → incoming), then *funds protected* (incoming → buyer's protected funds on the deal) |
| Payment or deposit fails or is cancelled | *payment failed* (recorded, no money moves) |
| Deposit succeeds | *deposit from M-Pesa* (M-Pesa → the user's available) |
| Buyer pays a deal from the wallet | *paid from wallet* (buyer's available → protected funds on the deal) |
| Buyer confirms / inspection ends / dispute released | deal becomes **release pending**; *release initiated* (protected → seller's pending release + fee pending); *release confirmed* (→ seller's available) and *transaction fee*; only then is the deal **completed** |
| Refund (seller refunds, missed dispatch, dispute refund) | *refund initiated* (protected → buyer's pending refund); *refund confirmed* (→ buyer's available); deal **refunded** |
| Withdrawal | *withdrawal requested* (available → withdrawing); *withdrawal sent* (→ M-Pesa) or *withdrawal failed* (money back to available) |

Rules: a buyer's payment never becomes the seller's available balance until
the deal is settled; only available money can be withdrawn, and only to the
user's own registered M-Pesa number; the wallet API accepts no balances from
the browser, and withdrawals are checked against the ledger under a database
lock. Releases and refunds are confirmed by a simulated settlement step
(`wallet.services.settle_payout`); withdrawals go through M-Pesa B2C, or test
mode, or staff (manual mode).

## M-Pesa payments

Code: `apps/payments/` (`mpesa.py` talks to Safaricom, `services.py` holds
the rules). Two tables record money moving: **Payments** (into SafeDeal: a
buyer paying a deal, or anyone depositing into their wallet) and **Payouts**
(releases, refunds and withdrawals), both visible in the admin.

1. **Paying in (STK Push).** The buyer clicks *Pay* on the deal page; the
   server asks Safaricom to show an M-Pesa PIN prompt on the buyer's phone.
   Safaricom then calls `/api/payments/callbacks/<secret>/stk/` with the result.
   The page also checks every few seconds, and after 10 seconds the server
   asks Safaricom directly (STK Push Query), so payments still complete on
   a laptop that Safaricom can't call back. **Wallet deposits** use the
   same STK Push, for an amount the user chooses.
2. **Withdrawals (B2C).** Released and refunded money goes into the user's
   SafeDeal wallet (see "Wallet and ledger"). A withdrawal sends it to their
   own M-Pesa number. The request goes to Safaricom only after the database
   change is saved; if it fails, the money returns to their available balance.

**Three modes**, chosen automatically from the settings:

| Mode | When | What happens |
|------|------|--------------|
| Test mode (simulated) | No `MPESA_CONSUMER_KEY` | Nothing is sent to Safaricom. The deal page shows *Enter PIN and pay* / *Cancel the prompt* buttons in place of the phone prompt; withdrawals complete at once with `SIM…` receipts |
| M-Pesa, manual withdrawals | STK keys set, no B2C keys | Real STK Push; withdrawals wait in the admin (*Payouts*) for staff to send by hand and enter the M-Pesa receipt |
| M-Pesa, full | STK and B2C keys set | Real STK Push and B2C withdrawals |

**Setting up the Daraja sandbox (free):**

1. Create an account at developer.safaricom.co.ke → *My Apps* → create an
   app with *Lipa Na M-Pesa Sandbox* and *M-Pesa Sandbox* (B2C) ticked.
2. Copy its **Consumer Key** and **Consumer Secret** into `MPESA_CONSUMER_KEY`
   and `MPESA_CONSUMER_SECRET`.
3. From the portal's test credentials, set `MPESA_SHORTCODE=174379` and
   `MPESA_PASSKEY` (the Lipa Na M-Pesa Online passkey shown there).
4. For payouts, also set `MPESA_B2C_SHORTCODE`, `MPESA_B2C_INITIATOR` and
   `MPESA_B2C_SECURITY_CREDENTIAL` (the portal generates the credential from
   the initiator password).
5. Safaricom must reach the callback URLs over public HTTPS, so on a laptop
   set `MPESA_CALLBACK_BASE_URL` to a tunnel address (e.g. ngrok); without
   one, payments in still complete through the status check, but B2C results
   won't arrive. On Render the site's own address is used.

**Checking the settings:** `python manage.py check_mpesa` tests the keys
without printing them, and `python manage.py check_mpesa --phone 07XXXXXXXX`
also sends a KES 1 prompt to that phone (use your own). If Safaricom answers
"Wrong credentials", `MPESA_SHORTCODE` and `MPESA_PASSKEY` don't belong
together: on the sandbox use `174379` with the passkey from *APIs → M-Pesa
Express → Simulate*, and keep `MPESA_ENV=sandbox`. Spaces or quotes copied
along with a value are removed automatically.

**What the buyer sees:** M-Pesa's result codes are turned into plain words
(for example code 2001 becomes "The M-Pesa PIN entered was wrong"). While a
prompt is still open Safaricom may answer the status check with code 4999
("still under processing"); SafeDeal keeps waiting rather than failing the
payment. If a payment was given up on but Safaricom's callback later brings
a receipt, the payment still counts.

The callback path is `/api/payments/callbacks/<secret>/…`: it avoids the
words "mpesa" and "safaricom", which Daraja refuses in callback URLs.
`MPESA_CALLBACK_SECRET` (defaults to a value derived from `DJANGO_SECRET_KEY`)
is part of the callback path, so only Safaricom, who is given the URL, can
reach those endpoints. For live payments set `MPESA_ENV=production` with
your own paybill/till and credentials from Safaricom. **Before handling
real money, get legal advice on holding funds for others in Kenya.**

### Who can open the admin

Only **superusers** can open `/admin/` or reverse a payment: the admin moves
real money. "Staff" status alone is not enough. The superuser is the account
in `DJANGO_SUPERUSER_EMAIL` (created or promoted on start, see Deployment).
Don't tick *Superuser status* for anyone else.

### Disputes: feedback, refunds and reversals

In the admin, open *Disputes* → the dispute. At the bottom (*Review*):

- **Feedback:** type in *Message / feedback* and save. Both sides see it in
  the dispute thread on the website and get a notification. The *Staff
  note* is internal and never shown to them.
- **Refund to wallet:** decision *Resolve: refund the buyer to their SafeDeal
  wallet*, with an explanation. The buyer can then withdraw it.
- **Refund to M-Pesa:** decision *Resolve: refund the buyer and send it back
  to their M-Pesa*. The refund goes to the wallet and is then reversed to the
  number the buyer paid from. If the deal was paid from the wallet (no M-Pesa
  receipt), the money stays in the wallet and the admin says why.
- **Release:** decision *Resolve: release the payment to the seller*.

The dispute page shows the buyer's payment (M-Pesa, wallet or test mode, and
the receipt). Before dispatch, the seller can also refund the buyer
themselves from the deal page. After dispatch, refunds go through a dispute.

### Reversals (sending a payment back)

Superusers can send an M-Pesa payment back to the number it came from with
Daraja's Transaction Reversal API. Only money sitting in the payer's
**available** balance can be reversed: a deposit they haven't spent, a
refunded deal or a late payment. Money protected in a live deal can't be:
refund the deal first, which puts it in the buyer's available balance.

- **Admin:** *Payments* → tick the payment → type a reason → action
  *Reverse on M-Pesa* → **Go**. The *Reversible?* column says whether a
  payment can be reversed now, and if not, why.
- **API (superuser session only):** `POST /api/payments/<id>/reverse/`
  with `{"reason": "…"}`.

The money is set aside (shown as "withdrawing" in the payer's wallet) until
Safaricom answers at `…/callbacks/<secret>/reversal/result/`; on failure or
timeout it returns to the available balance and the reversal can be tried
again. A payment is reversed at most once, always in full. A test-mode
payment (receipt starting `SIM`) is reversed in test mode:
it never reached Safaricom, so nothing is sent there.

Settings: `MPESA_REVERSAL_INITIATOR` and `MPESA_REVERSAL_SECURITY_CREDENTIAL`,
an API user of the paybill/till in `MPESA_SHORTCODE` with the *Org Reversals
Initiator* role (defaults: the B2C values). On the sandbox, use the initiator
name from the Daraja portal's test credentials and generate the security
credential there from its initiator password. Without them, the reversal
waits in *Payouts*: do it on the M-Pesa org portal, then enter the receipt.

## Look and feel

The design is warm and hand-made rather than glossy: a cream background,
flat solid colours (no glows or gradient text), **Fraunces** (a serif) for
headings and **Inter** for body text. Tokens are in
`frontend/src/styles/theme.css`; shared styling in `styles/polish.css`.

- **Home page:** the SafeDeal logo draws itself, the name appears letter by
  letter, then the tagline *"Your money is safe until your deal is done."*
  Below: a buyer–seller chat example, "Sound familiar?" notes, how it works,
  sections for buyers and sellers, and the fee.
- Wording on the wallet and payment screens is kept short, and there are no
  (i) info icons.
- Shared links (home page, deal, `/pay`, `/join`) get Open Graph previews,
  added server-side in `config/views.py`.

## Deployment (Render)

The repository deploys as a single Docker image (`Dockerfile`): stage one
builds the React app, stage two installs Django, collects static files
(served by WhiteNoise) and runs Gunicorn. `bin/start.sh` applies migrations
on every start, then launches the server.

### Render (free plan)

You don't need a database beforehand: `render.yaml` creates a free
PostgreSQL database and the web service together, both in Frankfurt (the
closest Render region to Kenya), and connects them.

1. Push the repository to GitHub (or GitLab).
2. Render dashboard → **New → Blueprint** → pick the repository → **Apply**.
3. Render asks for the variables marked `sync: false` (all of them are
   listed and explained in `.env.production.example`). Fill in:
   - `DJANGO_SUPERUSER_EMAIL` and `DJANGO_SUPERUSER_PASSWORD`: your admin
     login, created on the first start. The free plan has no shell, so
     `createsuperuser` cannot be run there. The admin account is never
     changed afterwards, so you can delete the password variable once you
     have signed in. If that email already has an ordinary account (you
     signed up as a buyer, say), also set `DJANGO_SUPERUSER_PROMOTE=true`:
     on the next start that account becomes an admin, keeping its password.
     Admins see an **Admin** link in the profile menu.
   - Leave all the others **blank** for now. `SITE_URL` and the allowed host
     default to `https://<service>.onrender.com`. With `EMAIL_BACKEND` blank,
     emails (including sign-in codes) appear in the service's **Logs** tab.
4. Wait for the deploy to finish, then open `https://<service>.onrender.com`.
5. To send real email, set `EMAIL_BACKEND` and the `GMAIL_*` variables (see
   "Email via Gmail API"). Set them all together: the app refuses to start
   with the Gmail backend but missing credentials.

`DJANGO_SECRET_KEY` is generated by Render. To take real (sandbox) M-Pesa
payments on Render, add the `MPESA_*` variables from `.env.production.example`.

**Free plan limits. Read these before relying on it:**

- **The database expires 30 days after it is created.** After that it is
  unreachable, and 14 days later Render deletes it with all its data.
  Before day 30, open the database in the dashboard and upgrade it to a
  paid instance type; the data is kept. Free databases are limited to 1 GB
  and have no backups.
- **The app sleeps** after 15 minutes without traffic; the next visit takes
  about a minute to wake it.

## Tests

```bash
.venv/bin/python manage.py test
```

The suite (240 tests) covers sign-in, roles, the deal rules and deadlines,
seller invitations (only the invited email can accept, once, before
expiry; decline; expiry), cancellation emails without duplicates, the fee,
M-Pesa payments and withdrawals, the ledger always balancing, share links,
and that people outside a deal can't see it. One test prints
`OSError: SMTP down` on purpose: it checks SafeDeal copes when email fails.
