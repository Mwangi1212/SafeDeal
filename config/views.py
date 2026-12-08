from urllib.parse import urlencode

from django.conf import settings
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import ensure_csrf_cookie


@ensure_csrf_cookie
def spa(request):
    """Serve the React app's index.html for every non-API route.

    ensure_csrf_cookie guarantees the browser has a csrftoken cookie the
    React app can echo back on POST/PUT/PATCH/DELETE requests.
    """
    if (settings.FRONTEND_DIST / "index.html").exists():
        return render(request, "index.html")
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
