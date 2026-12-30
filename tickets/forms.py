from datetime import datetime, time

from django import forms
from django.utils import timezone
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from accounts.models import User
from common import phones
from contacts.models import Collaborator
from inventory.models import Equipment, normalize_code

from .models import Ticket, WorkLogEntry

class DateWidget(forms.DateInput):
    """A date typed as 2026-12-21, or picked in the calendar (data-picker)."""

    def __init__(self, attrs=None):
        super().__init__({"data-picker": "date", "autocomplete": "off", **(attrs or {})},
                         format="%Y-%m-%d")


class TimeWidget(forms.TimeInput):
    def __init__(self, attrs=None):
        super().__init__({"data-picker": "time", "autocomplete": "off", **(attrs or {})},
                         format="%H:%M")


TICKET_FIELDS = (
    "number", "order_number", "title", "end_date", "end_time", "priority", "assignee",
    "req_name", "req_role", "req_department", "req_phone", "req_email",
    "eq_kind", "eq_kind_other", "eq_brand", "eq_model", "eq_asset_code", "eq_serial", "eq_os", "eq_location", "eq_personal",
    "category", "category_other", "description", "status", "observations",
)


def _clean_names(values):
    """Names typed or picked, each once, spaces tidied, in order."""
    seen, names = set(), []
    for v in values:
        name = " ".join(str(v).split())[:150]
        if name and name.casefold() not in seen:
            seen.add(name.casefold())
            names.append(name)
    return names


def helper_contact(name):
    """The contact for a technician who also took part: the saved one with this name, or a new one in the IT office."""
    same = [c for c in Collaborator.objects.filter(name__iexact=name).order_by("archived", "pk")]
    if not same:  # SQLite's iexact only folds ASCII: compare the rest here
        same = [c for c in Collaborator.objects.all() if c.name.casefold() == name.casefold()]
    return same[0] if same else Collaborator.objects.create(name=name, department="Gabinete de Informática")


class TicketForm(forms.ModelForm):
    """The whole paper form on one screen. Requester and equipment can come from saved records."""

    requester_id = forms.IntegerField(required=False, widget=forms.HiddenInput)
    equipment_id = forms.IntegerField(required=False, widget=forms.HiddenInput)
    save_contact = forms.BooleanField(label=_("Save to contacts"), required=False, initial=True)
    track_inventory = forms.BooleanField(label=_("Track in inventory"), required=False, initial=True)
    # opened_at is typed as a date and a time side by side, like the conclusion.
    opened_date = forms.DateField(label=_("Opening date"), widget=DateWidget())
    opened_time = forms.TimeField(label=_("Opening time"), widget=TimeWidget())

    class Meta:
        model = Ticket
        fields = TICKET_FIELDS
        widgets = {
            # Date pickers (static/js/app.js) show these in the technician's format; the values stay ISO.
            "end_date": DateWidget(),
            "end_time": TimeWidget(),
            # Suggestions from what was typed before: templates/components/suggestions.html
            "req_role": forms.TextInput(attrs={"list": "known-roles"}),
            "req_department": forms.TextInput(attrs={"list": "known-departments"}),
            "eq_brand": forms.TextInput(attrs={"list": "known-brands"}),
            "eq_model": forms.TextInput(attrs={"list": "known-models"}),
            "eq_os": forms.TextInput(attrs={"list": "known-systems"}),
            # Stays editable when a saved device is linked: it says where the work was done.
            "eq_location": forms.TextInput(attrs={"list": "known-locations", "data-own-value": ""}),
            "eq_personal": forms.CheckboxInput(attrs={"data-follows-link": ""}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assignee"].queryset = User.objects.filter(is_active=True)
        self.fields["eq_kind"].required = False
        self.fields["number"].required = False  # blank = the next free number
        self.duplicate = None  # an inventory record matching the typed equipment
        self.same_name = []  # saved contacts with the typed name but other details
        opened = self.initial.get("opened_at") or (self.instance.opened_at if self.instance.pk else None)
        if opened:
            opened = timezone.localtime(opened) if timezone.is_aware(opened) else opened
            self.initial.setdefault("opened_date", opened.date())
            self.initial.setdefault("opened_time", opened.time().replace(second=0, microsecond=0))
        # "Also took part": other technicians, as names (static/js/app.js, chips). Offered: whoever helped before
        # and the contacts of the IT office.
        if self.is_bound:
            self.helper_names = _clean_names(self.data.getlist("helper"))
        else:
            self.helper_names = [c.name for c in self.instance.helpers.all()] if self.instance.pk else []
        self.helper_choices = (Collaborator.objects.filter(archived=False)
                               .filter(Q(helped_on__isnull=False) | Q(department__icontains="informática")).distinct())
        if self.instance.pk:
            self.fields["requester_id"].initial = self.instance.requester_id
            self.fields["equipment_id"].initial = self.instance.equipment_id

    def clean_number(self):
        return self.cleaned_data.get("number") or Ticket.next_number()

    def clean(self):
        data = super().clean()
        day, at = data.get("opened_date"), data.get("opened_time")
        if day and at:
            self.instance.opened_at = timezone.make_aware(datetime.combine(day, at))
            if data.get("end_date"):
                end = datetime.combine(data["end_date"], data.get("end_time") or time.max)
                if timezone.make_aware(end) < self.instance.opened_at:
                    self.add_error("end_date", _("The conclusion can't be before the opening."))
        if data.get("end_time") and not data.get("end_date"):
            self.add_error("end_date", _("Fill in the conclusion date too."))
        rid, eid = data.get("requester_id"), data.get("equipment_id")
        self.collaborator = Collaborator.objects.filter(pk=rid).first() if rid else None
        self.equipment_obj = Equipment.objects.filter(pk=eid).first() if eid else None
        if not self.collaborator and data.get("save_contact") and data.get("req_name"):
            self._match_saved_contact(data)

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
                    self.add_error(None, forms.ValidationError(
                        _("This equipment is already in the inventory as “%(item)s”. Use the existing record, or untick “Track in inventory”."),
                        params={"item": self.duplicate},
                    ))
        return data

    def _match_saved_contact(self, data):
        """A typed name that's already saved uses that contact instead of creating a second one.

        With one match and nothing typed that contradicts it, the contact is linked. Otherwise the person decides.
        """
        same = lambda a, b: " ".join(a.split()).casefold() == " ".join(b.split()).casefold()  # noqa: E731
        matches = [c for c in Collaborator.objects.filter(archived=False).prefetch_related("phones", "emails")
                   if same(c.name, data["req_name"])]
        if not matches:
            return

        def agrees(c):
            known = {"req_role": [c.role], "req_department": [c.department],
                     "req_phone": [p.number for p in c.phones.all()], "req_email": [e.address for e in c.emails.all()]}
            parts = {"req_phone": phones.split, "req_email": phones.split_emails}
            typed = {f: [x for x in parts.get(f, lambda v: [v])(data.get(f) or "") if x] for f in known}
            return all(all(any(same(x, v) for v in values) for x in typed[f]) for f, values in known.items())

        if len(matches) == 1 and agrees(matches[0]):
            self.collaborator = matches[0]
            return
        self.same_name = matches
        self.add_error(None, forms.ValidationError(
            _("“%(name)s” is already in your contacts. Use the saved contact, or untick “Save to contacts” to keep these details on this ticket only."),
            params={"name": matches[0].name},
        ))

    def save_with_records(self, user):
        """Save the ticket, creating the contact / inventory record when asked."""
        t = self.save(commit=False)
        data = self.cleaned_data
        if self.collaborator:
            t.copy_requester(self.collaborator)
        elif data.get("save_contact") and t.req_name:
            c = Collaborator.objects.create(name=t.req_name, role=t.req_role, department=t.req_department,
                                            phone_prefix=getattr(user, "phone_prefix", ""))
            for i, number in enumerate(phones.split(t.req_phone)):
                c.phones.create(kind=phones.guess_kind(number), number=number, primary=i == 0)
            for i, address in enumerate(phones.split_emails(t.req_email)):
                c.emails.create(kind="institutional", address=address, primary=i == 0)
            t.requester = c
        else:
            t.requester = None

        if self.equipment_obj:
            t.copy_equipment(self.equipment_obj)
        elif data.get("track_inventory") and t.has_equipment and t.eq_kind:
            t.equipment = Equipment.objects.create(
                kind=t.eq_kind, kind_other=t.eq_kind_other, brand=t.eq_brand, model=t.eq_model,
                asset_code=t.eq_asset_code, serial=t.eq_serial, operating_system=t.eq_os,
                location=t.eq_location, personal=t.eq_personal, assigned_to=t.requester,
            )
        else:
            t.equipment = None
        if not t.pk:
            t.created_by = user
        t.save()
        t.helpers.set([helper_contact(name) for name in self.helper_names])
        return t


class ObservationsForm(forms.ModelForm):
    """The text beside the result on the ticket page."""

    class Meta:
        model = Ticket
        fields = ("observations",)


class LogEntryForm(forms.ModelForm):
    class Meta:
        model = WorkLogEntry
        fields = ("text", "minutes")
