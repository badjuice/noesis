from django.contrib.auth.backends import ModelBackend

from .models import User


class EmailOrUsernameBackend(ModelBackend):
    """Log in with the username or the e-mail address (any letter case for the e-mail).

    E-mail login only works when exactly one active account has that address, so two
    accounts sharing an e-mail can still log in with their usernames."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username and "@" in username:
            matches = list(User.objects.filter(email__iexact=username.strip(), is_active=True)[:2])
            if len(matches) == 1:
                username = matches[0].get_username()
        return super().authenticate(request, username=username, password=password, **kwargs)
