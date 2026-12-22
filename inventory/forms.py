from django import forms
from django.forms import inlineformset_factory

from contacts.models import Collaborator

from .models import Equipment, EquipmentLink, normalize_code

from contacts.forms import CorrectionMixin


class EquipmentForm(CorrectionMixin, forms.ModelForm):
    class Meta:
        model = Equipment
        fields = ("alias", "kind", "kind_other", "brand", "model", "asset_code", "serial", "operating_system",
                  "location", "personal", "assigned_to", "status", "notes")
        widgets = {  # suggestions: templates/components/suggestions.html
            "brand": forms.TextInput(attrs={"list": "known-brands"}),
            "model": forms.TextInput(attrs={"list": "known-models"}),
            "operating_system": forms.TextInput(attrs={"list": "known-systems"}),
            "location": forms.TextInput(attrs={"list": "known-locations"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assigned_to"].queryset = Collaborator.objects.filter(archived=False)

    # Normalised before the uniqueness check, so "cms-0087" clashes with "CMS-0087".
    def clean_asset_code(self):
        return normalize_code(self.cleaned_data["asset_code"])

    def clean_serial(self):
        return normalize_code(self.cleaned_data["serial"])


LinkFormSet = inlineformset_factory(Equipment, EquipmentLink, fields=("label", "url"), extra=0, can_delete=True)
