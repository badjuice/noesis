from django import forms
from django.forms import inlineformset_factory
from django.utils.translation import gettext_lazy as _

from .models import Collaborator, Email, Phone


class CorrectionMixin(forms.Form):
    """"Also correct closed tickets": for fixing a mistake, not for a change over time."""

    fix_closed = forms.BooleanField(label=_("Also correct the closed tickets"), required=False)


class CollaboratorForm(CorrectionMixin, forms.ModelForm):
    class Meta:
        model = Collaborator
        fields = ("name", "role", "department", "office", "notes")
        widgets = {  # suggestions: templates/components/suggestions.html
            "role": forms.TextInput(attrs={"list": "known-roles"}),
            "department": forms.TextInput(attrs={"list": "known-departments"}),
            "office": forms.TextInput(attrs={"list": "known-offices"}),
        }


class OnePrimaryFormSet(forms.BaseInlineFormSet):
    """At most one phone (or e-mail) can be the primary one."""

    def clean(self):
        super().clean()
        primaries = [f for f in self.forms if f.cleaned_data and not f.cleaned_data.get("DELETE") and f.cleaned_data.get("primary")]
        if len(primaries) > 1:
            raise forms.ValidationError(_("Only one can be marked as primary."))


PhoneFormSet = inlineformset_factory(Collaborator, Phone, formset=OnePrimaryFormSet, fields=("kind", "number", "primary"), extra=0, can_delete=True)
EmailFormSet = inlineformset_factory(Collaborator, Email, formset=OnePrimaryFormSet, fields=("kind", "address", "primary"), extra=0, can_delete=True)
