"""Tickets: the digital *Ficha de Assistência Técnica* (SPEC §3–§5)."""
from django.conf import settings
from django.db import models
from django.db.models import Max
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from common import phones
from inventory.models import COMPUTER_KINDS, KINDS, normalize_code

PRIORITIES = [("low", _("Low")), ("normal", _("Normal")), ("high", _("High")), ("critical", _("Critical"))]

CATEGORIES = [
    ("fault", _("Fault")),
    ("software", _("Software")),
    ("network", _("Network / Internet")),
    ("printing", _("Printing")),
    ("email", _("E-mail")),
    ("system", _("System / Application")),
    ("install", _("Installation / Configuration")),
    ("maintenance", _("Maintenance")),
    ("security", _("Security")),
    ("access", _("Access")),
    ("other", _("Other")),
]

# Result of the intervention (form §5). Order matches the paper form.
STATUSES = [
    ("solved", _("Solved")),
    ("partial", _("Partially solved")),
    ("unsolved", _("Unsolved")),
    ("pending", _("Pending")),
    ("sent_repair", _("Sent to repair")),
    ("awaiting_part", _("Awaiting part / material")),
    ("replacement", _("Replacement necessary")),
]
# Choosing one of these closes the ticket (SPEC §4).
FINAL_STATUSES = {"solved", "unsolved", "replacement"}
OPEN_STATUSES = [s for s, _label in STATUSES if s not in FINAL_STATUSES]


class TicketQuerySet(models.QuerySet):
    def by_priority(self):
        """Most urgent first, then newest. The stored values don't sort by urgency on their own."""
        rank = models.Case(*(models.When(priority=p, then=i) for i, (p, _label) in enumerate(PRIORITIES)),
                           default=0, output_field=models.IntegerField())
        return self.order_by(rank.desc(), "-number")

    def search(self, q):
        """Code (T-0003, #3, 0003), summary, requester, department, N.º Património, serial, order number or a technician who also took part."""
        q = (q or "").strip()
        if not q:
            return self
        num = q.upper().removeprefix("#").removeprefix("T-").lstrip("0")
        cond = (models.Q(title__icontains=q) | models.Q(req_name__icontains=q) | models.Q(req_department__icontains=q)
                | models.Q(eq_asset_code__icontains=q) | models.Q(eq_serial__icontains=q) | models.Q(order_number__icontains=q)
                | models.Q(helpers__name__icontains=q))
        if num.isdigit():
            cond |= models.Q(number=int(num))
        return self.filter(cond).distinct()

    def open(self):
        return self.exclude(status__in=FINAL_STATUSES)

    def closed(self):
        return self.filter(status__in=FINAL_STATUSES)


class Ticket(models.Model):
    # Header / §1 Request
    number = models.PositiveIntegerField(_("N.º Ficha"), unique=True)
    order_number = models.CharField(_("N.º de Ordem / Ticket"), max_length=60, blank=True)
    title = models.CharField(_("summary"), max_length=200)
    opened_at = models.DateTimeField(_("opened"), default=timezone.now)
    # When the work was finished, typed by the technician. closed_at is set by the app instead.
    end_date = models.DateField(_("conclusion date"), null=True, blank=True)
    end_time = models.TimeField(_("conclusion time"), null=True, blank=True)
    priority = models.CharField(_("priority"), max_length=10, choices=PRIORITIES, default="normal")
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name=_("technician"), null=True, blank=True,
                                 on_delete=models.SET_NULL, related_name="assigned_tickets")

    # §2 Requester: the ticket keeps its own copy of what the form shows.
    requester = models.ForeignKey("contacts.Collaborator", null=True, blank=True, on_delete=models.SET_NULL, related_name="tickets")
    # Other technicians who took part (an intern, a colleague of the IT office). Shown in the app only: the printed
    # form keeps its one responsible technician, like the paper one.
    helpers = models.ManyToManyField("contacts.Collaborator", blank=True, related_name="helped_on", verbose_name=_("also took part"))
    req_name = models.CharField(_("name"), max_length=150)
    req_role = models.CharField(_("role / function"), max_length=120, blank=True)
    req_department = models.CharField(_("department / service"), max_length=150, blank=True)
    req_phone = models.CharField(_("contact / extension"), max_length=40, blank=True)
    req_email = models.CharField(_("e-mail"), max_length=254, blank=True)

    # §3 Equipment: same idea.
    equipment = models.ForeignKey("inventory.Equipment", null=True, blank=True, on_delete=models.SET_NULL, related_name="tickets")
    eq_kind = models.CharField(_("type"), max_length=20, choices=KINDS, blank=True)
    eq_kind_other = models.CharField(_("other type"), max_length=60, blank=True)
    eq_brand = models.CharField(_("brand"), max_length=80, blank=True)
    eq_model = models.CharField(_("model"), max_length=120, blank=True)
    eq_asset_code = models.CharField(_("N.º Património / Inventário"), max_length=60, blank=True)
    eq_serial = models.CharField(_("serial number"), max_length=80, blank=True)
    eq_os = models.CharField(_("operating system"), max_length=80, blank=True)
    eq_location = models.CharField(_("location / office"), max_length=150, blank=True)
    eq_personal = models.BooleanField(_("personal device"), default=False)

    # §4 Reason
    category = models.CharField(_("type of request"), max_length=20, choices=CATEGORIES, default="other")
    category_other = models.CharField(_("other type of request"), max_length=80, blank=True)
    description = models.TextField(_("description of the problem / request"), blank=True)

    # §5 Result
    status = models.CharField(_("result"), max_length=20, choices=STATUSES, blank=True)
    observations = models.TextField(_("observations / recommendations"), blank=True)
    closed_at = models.DateTimeField(_("closed"), null=True, blank=True)
    closed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    starred_by = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="starred_tickets")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TicketQuerySet.as_manager()

    class Meta:
        ordering = ["-number"]

    def __str__(self):
        return f"{self.code} · {self.title}"

    def get_absolute_url(self):
        return reverse("ticket_detail", args=[self.number])

    @property
    def code(self):
        return f"T-{self.number:04d}"

    @property
    def is_closed(self):
        return self.status in FINAL_STATUSES

    @property
    def has_signed_form(self):
        return self.attachments.filter(kind="signed_form").exists()

    @property
    def eq_has_os(self):
        return self.eq_kind in COMPUTER_KINDS

    @property
    def has_equipment(self):
        return bool(self.eq_kind or self.eq_brand or self.eq_model or self.eq_asset_code or self.eq_serial)

    @property
    def eq_kind_label(self):
        return self.eq_kind_other if self.eq_kind == "other" and self.eq_kind_other else self.get_eq_kind_display()

    @staticmethod
    def next_number():
        return (Ticket.objects.aggregate(m=Max("number"))["m"] or 0) + 1

    def copy_requester(self, collaborator):
        d = collaborator.form_data()
        self.requester = collaborator
        self.req_name, self.req_role, self.req_department = d["name"], d["role"], d["department"]
        self.req_phone, self.req_email = d["phone"], d["email"]

    def copy_equipment(self, equipment):
        d = equipment.form_data()
        self.equipment = equipment
        self.eq_kind, self.eq_kind_other, self.eq_brand, self.eq_model = d["kind"], d["kind_other"], d["brand"], d["model"]
        self.eq_asset_code, self.eq_serial, self.eq_os = d["asset_code"], d["serial"], d["os"]
        self.eq_personal = d["personal"]
        # The location is where the work was done, which isn't always where the device usually is:
        # the device's own location only fills it when nothing was typed.
        self.eq_location = self.eq_location or d["location"]

    def changes(self):
        """Where the linked contact or device now says something else than this ticket recorded.

        {field: {"orig": text, "now": text, "now_value": raw}} for the requester and equipment fields. The
        ticket keeps what it recorded (SPEC §3); the page can show either. The location is left out: it is
        where the work was done, which isn't always where the device usually is.
        """
        out = {}

        def same(a, b):
            return " ".join(str(a or "").split()) == " ".join(str(b or "").split())

        def put(field, orig, now, orig_text=None, now_text=None):
            if not same(orig, now):
                out[field] = {"orig": orig_text if orig_text is not None else (orig or "—"),
                              "now": now_text if now_text is not None else (now or "—"), "now_value": now}

        c = self.requester
        if c is not None:
            d = c.form_data()
            put("req_name", self.req_name, d["name"])
            put("req_role", self.req_role, d["role"])
            put("req_department", self.req_department, d["department"])
            prefix = c.phone_prefix

            def whole(n):
                digits = "".join(ch for ch in n if ch.isdigit())
                return phones.direct_line(n, prefix).replace(" ", "") if phones.direct_line(n, prefix) else digits

            known = {whole(p.number) for p in c.phones.all()}
            typed = [whole(n) for n in phones.split(self.req_phone)]
            if (typed and not set(typed) <= known) or (not typed and d["phone"]):
                put("req_phone", self.req_phone, d["phone"], self.req_phone or "—",
                    phones.display(d["phone"], prefix) if d["phone"] else "—")
            mails = {e.address.casefold() for e in c.emails.all()}
            typed = [m.casefold() for m in phones.split_emails(self.req_email)]
            if (typed and not set(typed) <= mails) or (not typed and d["email"]):
                put("req_email", self.req_email, d["email"])
        e = self.equipment
        if e is not None:
            d = e.form_data()
            if self.eq_kind != d["kind"] or (d["kind"] == "other" and not same(self.eq_kind_other, d["kind_other"])):
                now = d["kind_other"] if d["kind"] == "other" and d["kind_other"] else dict(KINDS).get(d["kind"], d["kind"])
                out["eq_kind"] = {"orig": self.eq_kind_label or "—", "now": str(now or "—"), "now_value": d["kind"]}
            put("eq_brand", self.eq_brand, d["brand"])
            put("eq_model", self.eq_model, d["model"])
            put("eq_asset_code", self.eq_asset_code, normalize_code(d["asset_code"]))
            put("eq_serial", self.eq_serial, normalize_code(d["serial"]))
            if self.eq_kind in COMPUTER_KINDS and d["kind"] in COMPUTER_KINDS:
                put("eq_os", self.eq_os, d["os"])
            if self.eq_personal != d["personal"]:
                label = lambda p: str(_("personal") if p else _("institutional"))  # noqa: E731
                out["eq_personal"] = {"orig": label(self.eq_personal), "now": label(d["personal"]), "now_value": d["personal"]}
        return out

    def save(self, *args, **kwargs):
        self.eq_asset_code = normalize_code(self.eq_asset_code)
        self.eq_serial = normalize_code(self.eq_serial)
        if self.eq_kind not in COMPUTER_KINDS:
            self.eq_os = ""
        if self.category != "other":
            self.category_other = ""
        super().save(*args, **kwargs)


def refresh_open_tickets(collaborator=None, equipment=None, closed_too=False):
    """After a contact or device is edited, open tickets show the new details.

    Closed tickets are archives and keep what was true when they were closed (SPEC §3),
    unless the edit corrects a mistake (closed_too): a misspelt name, a wrong model.
    """
    tickets = Ticket.objects.all() if closed_too else Ticket.objects.open()
    if collaborator is not None:
        for t in tickets.filter(requester=collaborator):
            t.copy_requester(collaborator)
            t.save()
    if equipment is not None:
        for t in tickets.filter(equipment=equipment):
            t.copy_equipment(equipment)
            t.save()


# Field edits that go in the work log ("edited" events): what a technician changes in the ticket form. The
# result and the technician have their own events; long texts are named without their contents.
LOGGED_FIELDS = ["number", "order_number", "title", "opened_at", "end_date", "end_time", "priority",
                 "req_name", "req_role", "req_department", "req_phone", "req_email",
                 "eq_kind", "eq_kind_other", "eq_brand", "eq_model", "eq_asset_code", "eq_serial", "eq_os", "eq_location",
                 "eq_personal", "category", "category_other", "description", "observations"]
LONG_FIELDS = {"description", "observations"}


def field_label(name):
    try:
        label = str(Ticket._meta.get_field(name).verbose_name)
    except Exception:
        return name
    return label[:1].upper() + label[1:]


def shown_value(name, value):
    """A recorded value as it reads: choices by their label, yes / no, "—" for empty."""
    if value in ("", None):
        return "—"
    try:
        field = Ticket._meta.get_field(name)
    except Exception:
        return str(value)
    if field.choices:
        return str(dict(field.flatchoices).get(value, value))
    if isinstance(value, bool):
        return gettext("yes") if value else gettext("no")
    return str(value)


def snapshot(ticket):
    """The logged fields as plain values, for comparing before and after an edit."""
    out = {}
    for name in LOGGED_FIELDS:
        v = getattr(ticket, name)
        if hasattr(v, "hour") and hasattr(v, "year"):  # datetime
            v = timezone.localtime(v).strftime("%d/%m/%Y %H:%M") if timezone.is_aware(v) else v.strftime("%d/%m/%Y %H:%M")
        elif hasattr(v, "year"):  # date
            v = v.strftime("%d/%m/%Y")
        elif hasattr(v, "hour"):  # time
            v = v.strftime("%H:%M")
        out[name] = v if isinstance(v, bool) else ("" if v is None else str(v))
    return out


def changes(before, after):
    """[{"f", "before", "after"}] for what differs; long texts only by name. Values cut at 80 characters."""
    found = []
    for name in LOGGED_FIELDS:
        if before.get(name) != after.get(name):
            if name in LONG_FIELDS:
                found.append({"f": name})
            else:
                cut = lambda v: v if isinstance(v, bool) or len(v) <= 80 else v[:79] + "…"
                found.append({"f": name, "before": cut(before.get(name, "")), "after": cut(after.get(name, ""))})
    return found


class WorkLogEntry(models.Model):
    """One step the technician did on a ticket (SPEC §4a)."""

    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="log")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(default=timezone.now)
    text = models.TextField(_("what was done"))
    minutes = models.PositiveIntegerField(_("time spent (minutes)"), null=True, blank=True)
    is_event = models.BooleanField(default=False)  # written by the app (status change, link, …)
    # What the app recorded, so it reads as a sentence in the language of whoever looks:
    # "status" {"status", "previous"}, "assigned" {"name"}, "unassigned" {"name"}, "signed_form" {},
    # "solves" {"code"} and "solved_by" {"code"} (a "solves" link), "created" {"from"}, "edited" {"changes"},
    # "observations" {}, "linked" / "unlinked" {"kind", "code", "inverse"}, "files_added" {"n", "names"},
    # "file_removed" {"name"}, "file_renamed" {"before", "after"}, "group_separated" {"name"},
    # "article_linked" / "article_unlinked" {"title"}.
    # `text` keeps the sentence as first written, for search, exports and older entries.
    event = models.CharField(max_length=20, blank=True)
    event_data = models.JSONField(default=dict, blank=True)
    edited_at = models.DateTimeField(null=True, blank=True)
    history = models.JSONField(default=list, blank=True)  # previous versions: [{"text", "edited_at"}]

    class Meta:
        ordering = ["-created_at", "-id"]

    @staticmethod
    def sentence(event, data, author_name=""):
        """The event in plain words, in the active language. Markdown (bold) for the key part."""
        data = data or {}
        if event == "status":
            status = data.get("status") or ""
            label = dict(STATUSES).get(status)
            # "previous" is the result before the change ("" for none); entries from before it was kept lack it.
            before = dict(STATUSES).get(data.get("previous") or "") if "previous" in data else None
            if not label:
                if before:
                    return gettext("Result cleared (was **%(before)s**)") % {"before": before}
                return gettext("Result cleared")
            if status in FINAL_STATUSES:
                if before:
                    return gettext("Ticket closed: **%(before)s** → **%(result)s**") % {"before": before, "result": label}
                return gettext("Ticket closed: **%(result)s**") % {"result": label}
            if before:
                return gettext("Result changed: **%(before)s** → **%(result)s**") % {"before": before, "result": label}
            if "previous" in data:
                return gettext("Result set to **%(result)s**") % {"result": label}
            return gettext("Result changed to **%(result)s**") % {"result": label}
        if event == "assigned":
            if data.get("name") and data.get("name") == author_name:
                return gettext("Took on the ticket")
            return gettext("Assigned to **%(name)s**") % {"name": data.get("name", "")}
        if event == "unassigned":
            return gettext("%(name)s is no longer the technician") % {"name": data.get("name", "")}
        if event == "signed_form":
            return gettext("Signed form attached")
        if event == "solved_by":
            return gettext("Ticket closed: solved by **%(code)s**") % {"code": data.get("code", "")}
        if event == "solves":
            return gettext("Solves **%(code)s**") % {"code": data.get("code", "")}
        if event == "created":
            if data.get("from"):
                return gettext("Ticket opened, following up **%(code)s**") % {"code": data["from"]}
            return gettext("Ticket opened")
        if event == "edited":
            parts = []
            for c in data.get("changes", []):
                label = field_label(c.get("f", ""))
                if "before" in c:
                    parts.append(gettext("**%(field)s**: %(before)s → %(after)s") % {
                        "field": label, "before": shown_value(c["f"], c["before"]), "after": shown_value(c["f"], c["after"])})
                else:
                    parts.append(gettext("**%(field)s**") % {"field": label})
            return gettext("Changed %(fields)s") % {"fields": " · ".join(parts)} if parts else gettext("Details changed")
        if event == "observations":
            return gettext("Observations updated")
        if event in ("linked", "unlinked"):
            kind = data.get("kind", "")
            label = (TicketLink.INVERSE.get(kind) if data.get("inverse") else dict(TicketLink.KINDS).get(kind)) or kind
            text = gettext("Linked: %(kind)s **%(code)s**") if event == "linked" else gettext("Link removed: %(kind)s **%(code)s**")
            return text % {"kind": label, "code": data.get("code", "")}
        if event == "files_added":
            names = ", ".join(data.get("names", []))
            more = data.get("n", 0) - len(data.get("names", []))
            if more > 0:
                names += " " + gettext("and %(n)s more") % {"n": more}
            return gettext("Files attached (%(n)s): %(names)s") % {"n": data.get("n", 0), "names": names}
        if event == "file_removed":
            return gettext("File removed: %(name)s") % {"name": data.get("name", "")}
        if event == "file_renamed":
            return gettext("File renamed: %(before)s → **%(after)s**") % {"before": data.get("before", ""), "after": data.get("after", "")}
        if event == "group_separated":
            return gettext("Group separated: %(name)s") % {"name": data.get("name") or gettext("no name")}
        if event == "article_linked":
            return gettext("Article linked: **%(title)s**") % {"title": data.get("title", "")}
        if event == "article_unlinked":
            return gettext("Article unlinked: %(title)s") % {"title": data.get("title", "")}
        return ""

    # How each kind of automatic entry looks: an icon and a colour (tone-* in app.css), so they read apart
    # from what a technician wrote.
    STYLES = {
        "status": ("check-circle", "status"), "created": ("plus", "neutral"), "edited": ("pencil", "edit"),
        "observations": ("message", "edit"), "assigned": ("user", "people"), "unassigned": ("user", "people"),
        "linked": ("link", "link"), "unlinked": ("link", "link"), "solves": ("link", "link"), "solved_by": ("link", "link"),
        "files_added": ("paperclip", "file"), "file_removed": ("trash", "file"), "file_renamed": ("paperclip", "file"),
        "group_separated": ("layers", "file"), "signed_form": ("signature", "file"),
        "article_linked": ("book", "article"), "article_unlinked": ("book", "article"),
    }

    @property
    def style(self):
        icon, tone = self.STYLES.get(self.event, ("refresh", "neutral"))
        if self.event == "status" and (self.event_data or {}).get("status") in FINAL_STATUSES:
            tone = "closed"
        return {"icon": icon, "tone": tone}

    @property
    def display_text(self):
        if self.event:
            return self.sentence(self.event, self.event_data, self.author.name if self.author else "") or self.text
        return self.text

    @classmethod
    def log_event(cls, ticket, user, event, **data):
        """Record something the app did on a ticket."""
        text = cls.sentence(event, data, user.name if user else "")
        return cls.objects.create(ticket=ticket, author=user, is_event=True, event=event, event_data=data, text=text)


class TicketLink(models.Model):
    """Closed tickets never reopen; new work links back instead (SPEC §5)."""

    # "solves" closes the other ticket too, if it is still open, with this one's closing date (views.add_link).
    KINDS = [("follow_up", _("Follow-up of")), ("related", _("Related to")), ("duplicate", _("Duplicate of")),
             ("solves", _("Solves"))]

    # The same link read from the other ticket: T-0014 "Solved by" T-0055.
    INVERSE = {"follow_up": _("Followed up in"), "related": _("Related to"), "duplicate": _("Has a duplicate in"),
               "solves": _("Solved by")}

    from_ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="links_out")
    to_ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="links_in")
    kind = models.CharField(max_length=20, choices=KINDS, default="related")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # One link of each kind between two tickets: "Follow-up of" and "Solves" can both hold (adding one keeps the other).
        constraints = [models.UniqueConstraint(fields=["from_ticket", "to_ticket", "kind"], name="unique_ticket_link_kind")]

    def get_inverse_display(self):
        return self.INVERSE.get(self.kind, self.get_kind_display())
