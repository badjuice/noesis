"""Slows down password guessing, which matters once Noesis can be reached from the internet (Tailscale Funnel).

After LIMIT_USER wrong passwords for one username, or LIMIT_IP from one address, within WINDOW, logging in with
that username (or from that address) pauses until the window has passed, even with the right password. Kept in
the database, so the app's workers share it and a restart doesn't reset it.
"""
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

WINDOW = timedelta(minutes=15)
LIMIT_USER = 5
LIMIT_IP = 20


def client_ip(request):
    """The visitor's address. Behind a proxy we trust (NOESIS_BEHIND_PROXY: Tailscale serve or Funnel), the first
    address in X-Forwarded-For; otherwise the connection's."""
    if settings.SECURE_PROXY_SSL_HEADER:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
        if forwarded:
            return forwarded[:45]
    return request.META.get("REMOTE_ADDR", "")[:45]


def _key(username):
    return (username or "").strip().casefold()[:150]


def wait_minutes(request, username):
    """0 if this login may be tried; else the minutes to wait."""
    from .models import LoginFailure

    since = timezone.now() - WINDOW
    recent = LoginFailure.objects.filter(at__gte=since)
    by_user = recent.filter(username=_key(username)).order_by("at")
    by_ip = recent.filter(ip=client_ip(request)).order_by("at")
    for qs, limit in ((by_user, LIMIT_USER), (by_ip, LIMIT_IP)):
        times = list(qs.values_list("at", flat=True))
        if len(times) >= limit:
            free_at = times[-limit] + WINDOW
            return max(1, int((free_at - timezone.now()).total_seconds() // 60) + 1)
    return 0


def failed(request, username):
    from .models import LoginFailure

    LoginFailure.objects.filter(at__lt=timezone.now() - timedelta(days=1)).delete()
    LoginFailure.objects.create(username=_key(username), ip=client_ip(request))


def succeeded(request, username):
    from .models import LoginFailure

    LoginFailure.objects.filter(username=_key(username)).delete()
