from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.utils.translation import gettext_lazy as _

from .models import User


class SetupForm(UserCreationForm):
    """Creates the first (admin) account."""

    display_name = forms.CharField(label=_("Your name"), max_length=120)
    email = forms.EmailField(label=_("E-mail"), required=False)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("display_name", "email", "username")


class PreferencesForm(forms.ModelForm):
    language = forms.ChoiceField(label=_("Language"), choices=[("pt", "Português"), ("en", "English")])

    class Meta:
        model = User
        fields = ("display_name", "email", "avatar", "language", "theme", "color_mode", "date_format", "time_format", "week_start")


class LoginForm(AuthenticationForm):
    """The usual login form, labelled for username or e-mail."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = _("Username or e-mail")
