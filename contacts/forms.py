from django import forms
from django.forms import inlineformset_factory
from django.utils.translation import gettext_lazy as _

from common import phones

from .models import Collaborator, Email, Phone


class CorrectionMixin(forms.Form):
    """"Also correct closed tickets": for fixing a mistake, not for a change over time."""

    fix_closed = forms.BooleanField(label=_("Also correct the closed tickets"), required=False)


class CollaboratorForm(CorrectionMixin, forms.ModelForm):
    class Meta:
        model = Collaborator
        fields = ("name", "role", "department", "office", "phone_prefix", "notes")
        widgets = {  # suggestions: templates/components/suggestions.html
            "role": forms.TextInput(attrs={"list": "known-roles"}),
            "department": forms.TextInput(attrs={"list": "known-departments"}),
            "office": forms.TextInput(attrs={"list": "known-offices"}),
            "phone_prefix": forms.TextInput(attrs={"inputmode": "numeric", "pattern": "[0-9]*", "placeholder": "333"}),
        }

    def clean_phone_prefix(self):
        return clean_prefix(self.cleaned_data.get("phone_prefix"))


def clean_prefix(value):
    """Digits only (spaces are dropped): "333"."""
    value = "".join((value or "").split())
    if value and not value.isdigit():
        raise forms.ValidationError(_("Digits only, such as 333."))
    return value


class OnePrimaryFormSet(forms.BaseInlineFormSet):
    """At most one phone (or e-mail) can be the primary one.

    The form shows a radio button per row ("<prefix>-primary-pick", its value the row's prefix): it sets
    the rows' own primary boxes, so exactly the picked row is primary.
    """

    def __init__(self, data=None, *args, **kwargs):
        prefix = kwargs.get("prefix") or self.get_default_prefix()
        pick = data.get(f"{prefix}-primary-pick") if data is not None else None
        if pick is not None:
            data = data.copy()
            total = int(data.get(f"{prefix}-TOTAL_FORMS") or 0)
            for i in range(total):
                key = f"{prefix}-{i}-primary"
                if f"{prefix}-{i}" == pick:
                    data[key] = "on"
                else:
                    data.pop(key, None)
        super().__init__(data, *args, **kwargs)

    def clean(self):
        super().clean()
        primaries = [f for f in self.forms if f.cleaned_data and not f.cleaned_data.get("DELETE") and f.cleaned_data.get("primary")]
        if len(primaries) > 1:
            raise forms.ValidationError(_("Only one can be marked as primary."))


class PhoneForm(forms.ModelForm):
    class Meta:
        model = Phone
        fields = ("kind", "number", "primary")

    def clean_number(self):
        number = self.cleaned_data["number"]
        if len(phones.split(number)) > 1:
            raise forms.ValidationError(_("One number per row: add another row for the next one."))
        return number


PhoneFormSet = inlineformset_factory(Collaborator, Phone, form=PhoneForm, formset=OnePrimaryFormSet, fields=("kind", "number", "primary"), extra=0, can_delete=True)
EmailFormSet = inlineformset_factory(Collaborator, Email, formset=OnePrimaryFormSet, fields=("kind", "address", "primary"), extra=0, can_delete=True)
