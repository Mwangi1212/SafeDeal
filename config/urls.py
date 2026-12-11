"""
URL routing for the SafeDeal monolith.

  /admin/   Django admin (superusers only: disputes, refunds, reversals)
  /api/     REST API consumed by the React app
  /*        React single-page app (React Router handles the path)
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path

from .views import admin_login, spa

# The admin moves real money (refunds, reversals, payouts), so only
# superusers may open it. Plain "staff" status is not enough.
admin.site.has_permission = lambda request: request.user.is_active and request.user.is_superuser

api_patterns = [
    path("", include("apps.accounts.urls")),
    path("", include("apps.transactions.urls")),
    path("", include("apps.payments.urls")),
    path("", include("apps.wallet.urls")),
    path("", include("apps.disputes.urls")),
    path("", include("apps.notifications.urls")),
]

urlpatterns = [
    # Must come before admin.site.urls so it wins over the admin's own login.
    path("admin/login/", admin_login, name="admin-login"),
    path("admin/", admin.site.urls),
    path("api/", include(api_patterns)),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# Catch-all must stay last. It excludes api/, admin/, static/ and media/ so
# unknown API URLs return a real 404 instead of the SPA's HTML.
urlpatterns += [
    re_path(r"^(?!api/|admin/|static/|media/).*$", spa, name="spa"),
]
