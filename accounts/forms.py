import io
import uuid

from django import forms
from django.core.files.base import ContentFile
from PIL import Image, ImageOps
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from .models import User


class SetupForm(UserCreationForm):
    """Creates the first (admin) account."""

    display_name = forms.CharField(label=_("Your name"), max_length=120)
    email = forms.EmailField(label=_("E-mail"), required=False)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("display_name", "email", "username")


class NewPersonForm(UserCreationForm):
    """Another technician's account, made by a superuser in Preferences → Technicians."""

    display_name = forms.CharField(label=_("Name"), max_length=120)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("display_name", "username", "email", "may_add", "may_change", "may_delete")


AVATAR_SIZE = 512


class PreferencesForm(forms.ModelForm):
    language = forms.ChoiceField(label=_("Language"), choices=[("pt", "Português"), ("en", "English")])

    class Meta:
        model = User
        fields = ("display_name", "email", "avatar", "language", "theme", "color_mode", "date_format", "time_format", "week_start",
                  "phone_prefix", "show_phone_prefix", "show_phone_country", "avatar_style",
                  "start_page", "new_ticket_technician", "new_ticket_priority", "session_length")
        widgets = {"avatar": forms.ClearableFileInput(attrs={"accept": "image/*", "class": "sr-only", "data-avatar-input": ""})}

    def clean_phone_prefix(self):
        from contacts.forms import clean_prefix

        return clean_prefix(self.cleaned_data.get("phone_prefix"))

    # The options say the pattern (dd/mm/aaaa), with an example beside it: "12/11/2026" alone could be read both ways.
    DATE_PATTERNS = {"dmy": (_("dd/mm/yyyy"), "21/12/2026"), "mdy": (_("mm/dd/yyyy"), "12/21/2026"),
                     "ymd": (_("yyyy-mm-dd"), "2026-12-21")}
    TIME_PATTERNS = {"24": ("hh:mm", "14:30"), "12": ("hh:mm AM/PM", "2:30 PM")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, patterns in (("date_format", self.DATE_PATTERNS), ("time_format", self.TIME_PATTERNS)):
            self.fields[name].choices = [
                (value, format_html('{}<span class="ml-auto font-normal text-muted-foreground">{}</span>', *patterns[value]))
                for value, _label in self.fields[name].choices if value in patterns]
        from tickets.models import PRIORITIES
        self.fields["new_ticket_priority"] = forms.ChoiceField(label=_("Priority of a new ticket"), choices=PRIORITIES)
        # Left out of a post (an older page, a test): each stays as it was.
        for name in ("avatar_style", "start_page", "new_ticket_technician", "new_ticket_priority", "session_length"):
            self.fields[name].required = False
            self.initial.setdefault(name, getattr(self.instance, name))

    def _clean_kept(self, name):
        value = self.cleaned_data.get(name)
        return value if value not in (None, "") else getattr(self.instance, name)

    def clean_start_page(self):
        return self._clean_kept("start_page")

    def clean_new_ticket_technician(self):
        return self._clean_kept("new_ticket_technician")

    def clean_new_ticket_priority(self):
        return self._clean_kept("new_ticket_priority")

    def clean_session_length(self):
        return self._clean_kept("session_length")

    def clean_avatar_style(self):
        return self.cleaned_data.get("avatar_style") or self.instance.avatar_style or "initials"

    def clean_avatar(self):
        """Whatever arrives (cropped in the browser or not) is stored as a 512 × 512 square WebP,
        the shape the avatar is shown in."""
        avatar = self.cleaned_data.get("avatar")
        if not avatar or not hasattr(avatar, "content_type"):
            return avatar  # unchanged, or cleared
        try:
            img = Image.open(avatar)
            img = ImageOps.exif_transpose(img)
            if img.mode in ("RGBA", "LA", "P"):  # transparent parts on white, not black
                img = img.convert("RGBA")
                bg = Image.new("RGB", img.size, "white")
                bg.paste(img, mask=img.getchannel("A"))
                img = bg
            img = img.convert("RGB")
        except (OSError, Image.DecompressionBombError):
            raise forms.ValidationError(_("This file isn't a picture Noesis can read."))
        img = ImageOps.fit(img, (AVATAR_SIZE, AVATAR_SIZE), Image.LANCZOS)
        out = io.BytesIO()
        img.save(out, "WEBP", quality=88)
        return ContentFile(out.getvalue(), name=f"{uuid.uuid4().hex[:12]}.webp")


class LoginForm(AuthenticationForm):
    """The usual login form, labelled for username or e-mail."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = _("Username or e-mail")
