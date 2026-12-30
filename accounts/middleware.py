from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import translation

from common import formats, phones

from .models import User


class FirstRunMiddleware:
    """Until the first account exists, every page leads to the setup screen."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.has_users = False

    def __call__(self, request):
        if not self.has_users:
            self.has_users = User.objects.exists()
            setup = reverse("setup")
            if not self.has_users and request.path not in (setup, reverse("setup_restore"), "/healthz", "/robots.txt", "/manifest.webmanifest", "/sw.js", "/offline/") and not request.path.startswith("/static/"):
                return redirect(setup)
        return self.get_response(request)


class UserPreferencesMiddleware:
    """Pick the language: the technician's own choice, else the server default (NOESIS_LANGUAGE).

    The browser's language is ignored on purpose: an office in Cape Verde should get Portuguese
    even on a PC set up in English, unless the technician picks English in Preferences."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        language = settings.LANGUAGE_CODE
        if user and user.is_authenticated and user.language:
            language = user.language
        translation.activate(language)
        request.LANGUAGE_CODE = language
        formats.activate(user)
        signed_in = bool(user and user.is_authenticated)
        shown = phones.SHOW_PREFIX.set(signed_in and user.show_phone_prefix)
        country = phones.SHOW_COUNTRY.set(signed_in and user.show_phone_prefix and user.show_phone_country)
        try:
            response = self.get_response(request)
        finally:
            phones.SHOW_COUNTRY.reset(country)
            phones.SHOW_PREFIX.reset(shown)
        response.headers.setdefault("Content-Language", language)
        return response
