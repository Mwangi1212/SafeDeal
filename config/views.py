from django.conf import settings
from django.shortcuts import render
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
