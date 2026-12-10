from html import escape
from urllib.parse import urlencode

from django.conf import settings
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import ensure_csrf_cookie

SITE_DESCRIPTION = (
    "Buy and sell online with confidence. Pay by M-Pesa: SafeDeal holds the money "
    "until the buyer confirms delivery, then pays the seller."
)


def link_preview(request):
    """Title and description for the preview card that WhatsApp, Facebook,
    Telegram and others show when a SafeDeal link is pasted. Those apps read
    the page's Open Graph <meta> tags without running any JavaScript, so the
    server adds them.

    A deal invitation link (/deal/<token>) previews the item and price, so
    the person receiving it sees what it is before opening it. Only the
    title, price and role are shown: the description, names and contact
    details stay behind sign-in.
    """
    title, description = "SafeDeal: protected payments for online deals", SITE_DESCRIPTION
    parts = request.path.strip("/").split("/")
    if len(parts) == 2 and parts[0] == "deal":
        from django.db.models import Q

        from apps.transactions.models import Transaction

        deal = Transaction.objects.filter(
            Q(invite_token=parts[1]) | Q(seller_invite_token=parts[1]), status="pending_acceptance",
        ).first()
        if deal:
            side = deal.side_for_token(parts[1])
            title = f"{deal.title} · KES {deal.amount:,.0f} · SafeDeal"
            description = (
                f"You're invited to this deal as the {side.label.lower()}. Payment is made by M-Pesa and held "
                "by SafeDeal until the buyer confirms delivery. Open the link to see the terms and accept."
            )
    if len(parts) == 2 and parts[0] == "pay":
        from apps.transactions.sharing import owner_of

        owner = owner_of(parts[1])
        if owner:
            name = owner.get_full_name() or "this seller"
            title = f"Deal safely with {name} · SafeDeal"
            description = (
                f"Start a protected deal with {name}. You pay by M-Pesa and SafeDeal holds the money "
                "until you confirm you received the item."
            )
    if len(parts) == 2 and parts[0] == "join":
        from apps.transactions.sharing import owner_of

        owner = owner_of(parts[1], deal_links_only=False)
        if owner:
            name = owner.get_full_name() or "A friend"
            title = f"{name} invited you to SafeDeal"
            description = (
                "Buy and sell online without the fear of being scammed. Pay by M-Pesa; SafeDeal holds "
                "the money until the item is delivered. Join free."
            )
    return title, description


def open_graph_tags(request):
    title, description = link_preview(request)
    url = settings.SITE_URL + request.path
    image = settings.SITE_URL + settings.STATIC_URL + "og-image.png"
    tags = {
        "og:type": "website",
        "og:site_name": "SafeDeal",
        "og:title": title,
        "og:description": description,
        "og:url": url,
        "og:image": image,
        "og:image:width": "1200",
        "og:image:height": "630",
    }
    html = "".join(f'<meta property="{k}" content="{escape(v)}" />' for k, v in tags.items())
    html += '<meta name="twitter:card" content="summary_large_image" />'
    return html


@ensure_csrf_cookie
def spa(request):
    """Serve the React app's index.html for every non-API route, with link
    preview tags added.

    ensure_csrf_cookie guarantees the browser has a csrftoken cookie the
    React app can echo back on POST/PUT/PATCH/DELETE requests.
    """
    if (settings.FRONTEND_DIST / "index.html").exists():
        response = render(request, "index.html")
        response.content = response.content.replace(
            b"</head>", open_graph_tags(request).encode() + b"</head>", 1,
        )
        return response
    # Frontend not built yet: show a helpful page instead of a crash.
    return render(request, "frontend_not_built.html", status=503)


def admin_login(request):
    """Replace Django admin's password-only login with SafeDeal's own.

    The admin login form would let staff in with just a password, skipping
    the emailed code. Instead, send them to the SafeDeal login (password +
    code). It sets the same session, so the admin opens normally afterwards.
    """
    target = request.GET.get("next") or "/admin/"
    # Only ever send people back to a page on this site (no open redirects).
    if not url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}) or not target.startswith("/"):
        target = "/admin/"
    if request.user.is_authenticated and request.user.is_staff:
        return redirect(target)
    return redirect(f"/login?{urlencode({'next': target})}")
