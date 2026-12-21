from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Reminder


class ReminderForm(forms.ModelForm):
    class Meta:
        model = Reminder
        fields = ("text", "due_at")
        widgets = {"due_at": forms.DateTimeInput(attrs={"data-picker": "datetime", "data-no-now": "", "autocomplete": "off",
                                                          "class": "!w-auto"}, format="%Y-%m-%dT%H:%M")}
        error_messages = {"due_at": {"required": _("Choose when.")}}

    def __init__(self, *args, ticket=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.ticket = ticket or self.instance.ticket
        self.fields["text"].widget.attrs["rows"] = 2

    def clean(self):
        data = super().clean()
        if not (data.get("text") or "").strip() and not self.ticket:
            self.add_error("text", _("Write what to remember."))
        return data
