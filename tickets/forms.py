from django import forms
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from accounts.models import User
from contacts.models import Collaborator
from inventory.models import Equipment, normalize_code

from .models import Ticket, WorkLogEntry

TICKET_FIELDS = (
    "number", "order_number", "title", "opened_at", "intervention_date", "start_time", "end_time", "priority", "assignee",
    "req_name", "req_role", "req_department", "req_phone", "req_email",
    "eq_kind", "eq_kind_other", "eq_brand", "eq_model", "eq_asset_code", "eq_serial", "eq_os", "eq_location",
    "category", "category_other", "description", "status", "observations",
)


class TicketForm(forms.ModelForm):
    """The whole paper form on one screen. Requester and equipment can come from saved records."""

    requester_id = forms.IntegerField(required=False, widget=forms.HiddenInput)
    equipment_id = forms.IntegerField(required=False, widget=forms.HiddenInput)
    save_contact = forms.BooleanField(label=_("Save to contacts"), required=False, initial=True)
    track_inventory = forms.BooleanField(label=_("Track in inventory"), required=False, initial=True)

    class Meta:
        model = Ticket
        fields = TICKET_FIELDS
        widgets = {
            "opened_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "intervention_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "start_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "end_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assignee"].queryset = User.objects.filter(is_active=True)
        self.fields["eq_kind"].required = False
        self.fields["number"].required = False  # blank = the next free number
        self.duplicate = None  # an inventory record matching the typed equipment
        if self.instance.pk:
            self.fields["requester_id"].initial = self.instance.requester_id
            self.fields["equipment_id"].initial = self.instance.equipment_id

    def clean_number(self):
        return self.cleaned_data.get("number") or Ticket.next_number()

    def clean(self):
        data = super().clean()
        rid, eid = data.get("requester_id"), data.get("equipment_id")
        self.collaborator = Collaborator.objects.filter(pk=rid).first() if rid else None
        self.equipment_obj = Equipment.objects.filter(pk=eid).first() if eid else None

        for f in ("eq_asset_code", "eq_serial"):
            data[f] = normalize_code(data.get(f))
        typed_equipment = any(data.get(f) for f in ("eq_brand", "eq_model", "eq_asset_code", "eq_serial"))
        if not self.equipment_obj and typed_equipment and data.get("track_inventory"):
            if not data.get("eq_kind"):
                self.add_error("eq_kind", _("Choose the type of equipment to track it in the inventory."))
            cond = Q()
            if data.get("eq_asset_code"):
                cond |= Q(asset_code__iexact=data["eq_asset_code"])
            if data.get("eq_serial"):
                cond |= Q(serial__iexact=data["eq_serial"])
            if cond:
                self.duplicate = Equipment.objects.filter(cond).first()
                if self.duplicate:
                    raise forms.ValidationError(
                        _("This equipment is already in the inventory as “%(item)s”. Use the existing record, or untick “Track in inventory”."),
                        params={"item": self.duplicate},
                    )
        return data

    def save_with_records(self, user):
        """Save the ticket, creating the contact / inventory record when asked."""
        t = self.save(commit=False)
        data = self.cleaned_data
        if self.collaborator:
            t.copy_requester(self.collaborator)
        elif data.get("save_contact") and t.req_name:
            c = Collaborator.objects.create(name=t.req_name, role=t.req_role, department=t.req_department)
            if t.req_phone:
                c.phones.create(kind="extension", number=t.req_phone, primary=True)
            if t.req_email:
                c.emails.create(kind="institutional", address=t.req_email, primary=True)
            t.requester = c
        else:
            t.requester = None

        if self.equipment_obj:
            t.copy_equipment(self.equipment_obj)
        elif data.get("track_inventory") and t.has_equipment and t.eq_kind:
            t.equipment = Equipment.objects.create(
                kind=t.eq_kind, kind_other=t.eq_kind_other, brand=t.eq_brand, model=t.eq_model,
                asset_code=t.eq_asset_code, serial=t.eq_serial, operating_system=t.eq_os,
                location=t.eq_location, assigned_to=t.requester,
            )
        else:
            t.equipment = None
        if not t.pk:
            t.created_by = user
        t.save()
        return t


class LogEntryForm(forms.ModelForm):
    class Meta:
        model = WorkLogEntry
        fields = ("text", "minutes")
