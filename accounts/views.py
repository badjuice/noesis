from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_not_required
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils import translation
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .forms import PreferencesForm, SetupForm
from .models import User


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
        messages.success(request, _("Preferences saved."))
        return redirect("preferences")
    return render(request, "accounts/preferences.html", {"form": form, "phone_country_code": settings.PHONE_COUNTRY_CODE})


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
