from django.contrib.auth.decorators import login_not_required
from django.http import HttpResponse
from django.urls import include, path

from common import pwa
from common import views as common_views


@login_not_required
def healthz(request):
    """For Docker's health check and uptime monitors: 200 when the app answers."""
    return HttpResponse("ok", content_type="text/plain")


@login_not_required
def robots(request):
    """Nothing here is for search engines."""
    return HttpResponse("User-agent: *\nDisallow: /\n", content_type="text/plain")


urlpatterns = [
    path("healthz", healthz),
    path("robots.txt", robots),
    path("manifest.webmanifest", pwa.manifest, name="manifest"),
    path("sw.js", pwa.service_worker, name="service_worker"),
    path("offline/", pwa.offline, name="offline"),
    path("whats-new/", common_views.whats_new, name="whats_new"),
    path("credits/", common_views.credits, name="credits"),
    path("search/", common_views.search, name="search"),
    path("", include("tickets.urls")),
    path("", include("accounts.urls")),
    path("contacts/", include("contacts.urls")),
    path("inventory/", include("inventory.urls")),
    path("kb/", include("knowledge.urls")),
    path("reminders/", include("reminders.urls")),
    path("data/", include("transfer.urls")),
    path("files/", include("common.urls")),
]
