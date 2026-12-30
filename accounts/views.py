from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_not_required
from django.contrib.sessions.models import Session
from django.utils import timezone
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import NoReverseMatch, reverse
from django.utils import translation
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .forms import NewPersonForm, PreferencesForm, SetupForm
from .models import User


def start_url(user):
    """The page this technician wants the app to open on (Preferences → Tickets and lists)."""
    try:
        return reverse(user.start_page or "dashboard")
    except NoReverseMatch:
        return reverse("dashboard")


def keep_logged_in(request, user):
    """How long this login lasts (Preferences → Security): 0 ends it when the browser closes."""
    request.session.set_expiry(user.session_length if user.session_length else 0)


class LoginView(auth_views.LoginView):
    """Logging in: the session lasts as long as the technician chose, and the app opens on their page."""
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        from . import throttle

        minutes = throttle.wait_minutes(request, request.POST.get("username", ""))
        if minutes:  # too many wrong passwords: not even checked, so guessing gets nowhere
            form = self.get_form_class()(request, initial={"username": request.POST.get("username", "")})  # unbound: no check
            paused = _("Too many wrong passwords. Try again in %(n)s minutes.") % {"n": minutes}
            return self.render_to_response(self.get_context_data(form=form, paused=paused), status=429)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        from . import throttle

        throttle.succeeded(self.request, self.request.POST.get("username", ""))
        response = super().form_valid(form)
        keep_logged_in(self.request, form.get_user())
        return response

    def form_invalid(self, form):
        from . import throttle

        throttle.failed(self.request, self.request.POST.get("username", ""))
        return super().form_invalid(form)

    def get_default_redirect_url(self):
        return start_url(self.request.user)


def other_sessions(user, current_key):
    """The user's other logins that haven't ended (other browsers, the phone…)."""
    found = []
    for s in Session.objects.filter(expire_date__gt=timezone.now()).exclude(session_key=current_key):
        if str(s.get_decoded().get("_auth_user_id")) == str(user.pk):
            found.append(s)
    return found


@require_POST
def logout_others(request):
    """Preferences → Security: log out everywhere else, for a lost phone or a shared computer."""
    gone = other_sessions(request.user, request.session.session_key)
    Session.objects.filter(session_key__in=[s.session_key for s in gone]).delete()
    messages.success(request, _("Logged out of the other devices (%(n)s).") % {"n": len(gone)} if gone else _("There were no other devices to log out of."))
    return redirect(f"{reverse('preferences')}#security")


@login_not_required
@never_cache
@require_POST
def setup_restore(request):
    """First run on a new computer: start from a complete copy instead of a new account (transfer/snapshot.py).
    Only while no account exists, like the setup page."""
    if User.objects.exists():
        raise Http404
    from transfer.views import _restore
    upload = request.FILES.get("file")
    if not upload:
        messages.error(request, _("Choose the complete copy (.zip) to restore."))
        return redirect("setup")
    return _restore(request, upload) or redirect("setup")


@login_not_required
@never_cache
def setup(request):
    """First-run screen: create the admin account. Gone once any account exists."""
    if User.objects.exists():
        raise Http404
    form = SetupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save(commit=False)
        user.is_staff = user.is_superuser = True
        user.save()
        login(request, user)
        messages.success(request, _("Welcome to Noesis! Your account is ready."))
        return redirect("dashboard")
    return render(request, "accounts/setup.html", {"form": form})


def preferences(request):
    # A copy: a form that doesn't validate must not change the user shown in the rest of the page.
    form = PreferencesForm(request.POST or None, request.FILES or None, instance=User.objects.get(pk=request.user.pk))
    if request.method == "POST" and form.is_valid():
        user = form.save()
        translation.activate(user.language)
        keep_logged_in(request, user)  # a new length counts from now, for this device too
        messages.success(request, _("Preferences saved."))
        return redirect("preferences")
    return render(request, "accounts/preferences.html", {
        "form": form, "phone_country_code": settings.PHONE_COUNTRY_CODE,
        "other_sessions": len(other_sessions(request.user, request.session.session_key)),
        "addresses": access_addresses(request),
        **people_context(request),
    })


def people_context(request, new_form=None):
    """Preferences → Technicians: only for superusers (the first account, and any made one later)."""
    if not request.user.is_superuser:
        return {}
    people = sorted(User.objects.order_by("-is_active", "display_name", "username"), key=lambda p: p != request.user)  # oneself first
    return {"people": people, "access_levels": User._meta.get_field("access").choices,
            "new_person_form": new_form or NewPersonForm()}


def _superuser_only(request):
    if not request.user.is_superuser:
        raise Http404


@require_POST
def person_add(request):
    _superuser_only(request)
    form = NewPersonForm(request.POST)
    if form.is_valid():
        person = form.save()
        messages.success(request, _("%(name)s can now log in as %(username)s.") % {"name": person.name, "username": person.username})
        return redirect(f"{reverse('preferences')}#people")
    messages.error(request, _("The account wasn't made: check the fields under Technicians."))
    return render(request, "accounts/preferences.html", {
        "form": PreferencesForm(instance=User.objects.get(pk=request.user.pk)), "phone_country_code": settings.PHONE_COUNTRY_CODE,
        "other_sessions": len(other_sessions(request.user, request.session.session_key)),
        "addresses": access_addresses(request), **people_context(request, form),
    })


@require_POST
def person_save(request, pk):
    """Change another account's access, turn it off or on, or give it a new password. Not one's own (no locking
    oneself out); a superuser's access stays full."""
    from django.contrib.auth import password_validation
    from django.core.exceptions import ValidationError
    from django.shortcuts import get_object_or_404

    _superuser_only(request)
    person = get_object_or_404(User, pk=pk)
    back = f"{reverse('preferences')}#people"
    if person == request.user:
        messages.error(request, _("Your own access can't be changed here."))
        return redirect(back)
    access = request.POST.get("access", person.access)
    if access not in dict(User._meta.get_field("access").choices) or (person.is_superuser and access != "full"):
        messages.error(request, _("That access can't be given to %(name)s.") % {"name": person.name})
        return redirect(back)
    person.access = access
    person.is_active = request.POST.get("active") == "on"
    password = request.POST.get("password", "")
    if password:
        try:
            password_validation.validate_password(password, person)
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
            return redirect(back)
        person.set_password(password)
    person.save()
    if not person.is_active or password:  # turned off, or a new password: its open sessions end
        for s in other_sessions(person, None):
            s.delete()
    messages.success(request, _("%(name)s: saved.") % {"name": person.name})
    return redirect(back)


def access_addresses(request):
    """Where the app answers from other devices (NOESIS_CSRF_TRUSTED_ORIGINS in .env), and this one."""
    here = request.build_absolute_uri("/").rstrip("/")
    seen, found = set(), []
    for url in [here, *settings.CSRF_TRUSTED_ORIGINS]:
        if url not in seen:
            seen.add(url)
            found.append({"url": url, "here": url == here, "secure": url.startswith("https://")})
    return found


@require_POST
def set_appearance(request):
    """Top-bar theme switch: remembered on the account."""
    user = request.user
    theme = request.POST.get("theme")
    mode = request.POST.get("color_mode")
    if theme in dict(User.THEMES):
        user.theme = theme
    if mode in dict(User.MODES):
        user.color_mode = mode
    user.save(update_fields=["theme", "color_mode"])
    return HttpResponse(status=204)
