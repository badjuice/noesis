import json
import re

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Case, Count, F, IntegerField, Q, Value, When
from django.db.models.functions import Coalesce, NullIf
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone, translation
from django.utils.dateparse import parse_date
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from common.lists import Folded, chosen_sort, chosen_view
from common.markdown import attachment_ids
from common import previews
from common.models import Attachment, FileGroup, FileTag
from common.suggest import suggestions, unique_values
from contacts.models import Collaborator
from inventory.models import Equipment, normalize_code
from knowledge.models import Article
from reminders.models import Reminder
from reminders.views import new_form as new_reminder_form

from .forms import LogEntryForm, ObservationsForm, TicketForm
from .mentions import mentioned_in
from .models import FINAL_STATUSES, OPEN_STATUSES, PRIORITIES, STATUSES, Ticket, TicketLink, WorkLogEntry, changes, snapshot

STATUS_LABELS = dict(STATUSES)
User = get_user_model()


def _filters():
    """The quick filters above the list: key, label and icon."""
    return [
        ("all", _("All"), "list"), ("mine", _("Mine"), "user"), ("assigned", _("Assigned"), "users"),
        ("unassigned", _("Unassigned"), "user-x"), ("starred", _("Starred"), "star"), ("open", _("Open"), "clock"),
        ("closed", _("Closed"), "lock"), ("unsigned", _("Needs signed form"), "signature"),
    ]


def _claim_attachments(ticket, *texts):
    """Files pasted into a Markdown field belong to the ticket once it's saved."""
    ids = attachment_ids(*texts)
    if ids:
        Attachment.objects.filter(pk__in=ids, ticket__isnull=True, equipment__isnull=True).update(ticket=ticket)


def apply_status(ticket, status, user):
    """Change the result; a final result closes the ticket. Logged in the work log."""
    if status == ticket.status:
        return
    previous = ticket.status or ""
    ticket.status = status
    if status in FINAL_STATUSES:
        ticket.closed_at = timezone.now()
        ticket.closed_by = user
    ticket.save()
    WorkLogEntry.log_event(ticket, user, "status", status=status, previous=previous)


def log_assignee(ticket, old, user):
    """Record a technician change in the work log. `old` is the previous assignee (or None)."""
    if ticket.assignee_id == (old.pk if old else None):
        return
    if ticket.assignee:
        WorkLogEntry.log_event(ticket, user, "assigned", name=ticket.assignee.name)
    else:
        WorkLogEntry.log_event(ticket, user, "unassigned", name=old.name)


# ---------------------------------------------------------------- dashboard

DASHBOARD_REMINDERS = 5


def _dashboard_reminders(user):
    """Every due reminder, then the next ones up to five."""
    mine = Reminder.objects.filter(owner=user).pending().select_related("ticket")
    due = list(mine.filter(due_at__lte=timezone.now()))
    return due + list(mine.filter(due_at__gt=timezone.now())[:max(DASHBOARD_REMINDERS - len(due), 0)])

def dashboard(request):
    me = request.user
    if request.GET.get("source") == "app" and getattr(me, "start_page", "dashboard") != "dashboard":
        from accounts.views import start_url  # opened from the installed app: its own start page
        return redirect(start_url(me))
    open_qs = Ticket.objects.open()
    closed = Ticket.objects.closed().filter(closed_at__isnull=False).only("opened_at", "closed_at")
    hours = [(t.closed_at - t.opened_at).total_seconds() / 3600 for t in closed]
    avg = sum(hours) / len(hours) if hours else None
    unsigned = Ticket.objects.closed().exclude(attachments__kind="signed_form").count()
    stats = [
        # label, figure, list filter, icon, color (theme.css .hue-*)
        (_("Open tickets"), open_qs.count(), "?f=open", "ticket", "hue-tickets"),
        (_("Unassigned"), open_qs.filter(assignee__isnull=True).count(), "?f=unassigned", "user-x", "hue-warning"),
        (_("Awaiting part / material"), open_qs.filter(status="awaiting_part").count(), "?f=open&result=awaiting_part",
         "package", "hue-warning"),
        (_("Needs signed form"), unsigned, "?f=unsigned", "signature", "hue-danger"),
    ]
    return render(request, "tickets/dashboard.html", {
        "stats": stats,
        "avg_hours": avg,
        "my_open": open_qs.filter(assignee=me).by_priority()[:8],
        "starred": Ticket.objects.filter(starred_by=me).select_related("assignee").order_by(F("closed_at").asc(nulls_first=True), "-number")[:6],
        "reminders": _dashboard_reminders(me),
        "recent": WorkLogEntry.objects.select_related("ticket", "author")[:8],
    })


# ---------------------------------------------------------------- list

def _day(value):
    """A date from the filter bar, or None when it is empty or not a real date."""
    try:
        return parse_date(value or "")
    except ValueError:
        return None


def _rank(field, choices):
    """Order a choice field as its choices are listed; empty first."""
    return Case(*(When(**{field: key}, then=Value(i)) for i, (key, _label) in enumerate(choices)),
                default=Value(-1), output_field=IntegerField())


# Columns of the list that sort when their heading is clicked. "-" in front means descending.
SORTS = {
    "code": lambda: F("number"),
    "opened": lambda: F("opened_at"),
    "updated": lambda: F("updated_at"),
    "title": lambda: Folded("title"),
    "requester": lambda: Folded("req_name"),
    "tech": lambda: Folded(Coalesce(NullIf("assignee__display_name", Value("")),
                                   NullIf("assignee__first_name", Value("")), "assignee__username")),
    "priority": lambda: _rank("priority", PRIORITIES),
    "result": lambda: _rank("status", STATUSES),
}
DEFAULT_SORT = "-code"  # newest first
# The card view's sort picker: key, label, first direction.
SORT_OPTIONS = [
    ("code", gettext_lazy("Code"), "-"), ("opened", gettext_lazy("Opened"), "-"), ("updated", gettext_lazy("Last updated"), "-"),
    ("title", gettext_lazy("Summary"), ""), ("requester", gettext_lazy("Requester"), ""), ("tech", gettext_lazy("Technician"), ""),
    ("priority", gettext_lazy("Priority"), "-"), ("result", gettext_lazy("Result"), ""),
]


def _sorted(qs, sort):
    key = sort.lstrip("-")
    if key not in SORTS:
        sort, key = DEFAULT_SORT, DEFAULT_SORT.lstrip("-")
    expr = SORTS[key]()
    by = expr.desc(nulls_last=True) if sort.startswith("-") else expr.asc(nulls_last=True)
    return qs.order_by(by, "-number"), sort


def ticket_list(request):
    g = request.GET
    f = g.get("f", "all")
    result = g.get("result", "")
    q = g.get("q", "").strip()
    requester = " ".join(g.get("requester", "").split())
    device = " ".join(g.get("equipment", "").split())
    tech = g.get("tech", "")
    priority = g.get("priority", "") if g.get("priority") in dict(PRIORITIES) else ""
    since, until = _day(g.get("from")), _day(g.get("to"))
    if since and until and since > until:
        since, until = until, since

    qs = Ticket.objects.select_related("assignee").annotate(
        star_count=Count("starred_by", filter=Q(starred_by=request.user)))
    qs = {
        "mine": qs.filter(assignee=request.user),
        "assigned": qs.filter(assignee__isnull=False),
        "unassigned": qs.filter(assignee__isnull=True),
        "starred": qs.filter(starred_by=request.user),
        "open": qs.open(),
        "closed": qs.closed(),
        "unsigned": qs.closed().exclude(attachments__kind="signed_form"),
    }.get(f, qs)
    if result:
        qs = qs.filter(status=result) if result != "none" else qs.filter(status="")
    qs = qs.search(q)
    if requester:
        qs = qs.filter(Q(req_name__icontains=requester) | Q(requester__name__icontains=requester))
    if device:
        code = normalize_code(device)
        qs = qs.filter(Q(eq_asset_code__icontains=code) | Q(eq_serial__icontains=code)
                       | Q(equipment__asset_code__icontains=code) | Q(equipment__serial__icontains=code)
                       | Q(eq_model__icontains=device) | Q(eq_brand__icontains=device)
                       | Q(equipment__model__icontains=device) | Q(equipment__brand__icontains=device)
                       | Q(equipment__alias__icontains=device))
    if tech == "none":
        qs = qs.filter(assignee__isnull=True)
    elif tech.isdigit():
        qs = qs.filter(assignee_id=int(tech))
    if priority:
        qs = qs.filter(priority=priority)
    # Dates are the day the ticket was opened, in local time, both ends included.
    if since:
        qs = qs.filter(opened_at__date__gte=since)
    if until:
        qs = qs.filter(opened_at__date__lte=until)
    tickets, sort = _sorted(qs.distinct(), chosen_sort(request, "tickets", SORTS))

    more = {"requester": requester, "equipment": device, "tech": tech, "priority": priority,
            "from": since.isoformat() if since else "", "to": until.isoformat() if until else ""}
    context = {
        "tickets": tickets, "count": tickets.count(), "filters": _filters(), "active": f, "q": q, "result": result,
        "statuses": STATUSES, "priorities": PRIORITIES, "sort": sort, "sort_options": SORT_OPTIONS, "more": more, "more_on": sum(bool(v) for v in more.values()),
        "filtered": f != "all" or bool(result or q) or any(more.values()),
        "view": chosen_view(request, "tickets"),
    }
    if request.headers.get("HX-Request"):
        return render(request, "tickets/_results.html", context)
    techs = User.objects.filter(is_active=True).order_by("display_name", "first_name", "username")
    context.update(
        techs=techs if techs.count() > 1 or tech else [],
        known_requesters=unique_values(Collaborator.objects.filter(archived=False).values_list("name", flat=True),
                                   Ticket.objects.order_by().values_list("req_name", flat=True).distinct()),
        known_devices=Equipment.objects.filter(archived=False).exclude(asset_code="").order_by("asset_code")
        .values_list("asset_code", "brand", "model"),
    )
    return render(request, "tickets/list.html", context)


# ---------------------------------------------------------------- create / edit

def ticket_edit(request, number=None):
    ticket = get_object_or_404(Ticket, number=number) if number else None
    if ticket and ticket.is_closed:
        messages.error(request, _("This ticket is closed and can't be edited. Create a related ticket instead."))
        return redirect(ticket)

    source = None
    initial = {}
    if not ticket:
        # Who takes it and how urgent, as chosen in Preferences → Tickets and lists.
        me = request.user
        initial = {"number": Ticket.next_number(), "opened_at": timezone.localtime(),
                   "assignee": me if getattr(me, "new_ticket_technician", "me") != "none" else None,
                   "priority": getattr(me, "new_ticket_priority", "") or "normal"}
        source = Ticket.objects.filter(number=request.GET.get("from") or 0).first()
        if source:
            # "New related ticket": start from the old one's details (SPEC §5).
            for f in ("req_name", "req_role", "req_department", "req_phone", "req_email", "eq_kind", "eq_kind_other",
                      "eq_brand", "eq_model", "eq_asset_code", "eq_serial", "eq_os", "eq_location", "category",
                      "category_other", "priority", "title", "description"):
                initial[f] = getattr(source, f)
            initial["requester_id"] = source.requester_id
            initial["equipment_id"] = source.equipment_id
        # "New ticket" from a contact or a device page starts with it filled in.
        prefill = Ticket()
        c = Collaborator.objects.filter(pk=request.GET.get("requester") or 0).first()
        e = Equipment.objects.filter(pk=request.GET.get("equipment") or 0).first()
        if e and not c and e.assigned_to:
            c = e.assigned_to
        if c:
            prefill.copy_requester(c)
            initial.update(requester_id=c.pk, req_name=prefill.req_name, req_role=prefill.req_role,
                           req_department=prefill.req_department, req_phone=prefill.req_phone, req_email=prefill.req_email)
        if e:
            prefill.copy_equipment(e)
            initial.update(equipment_id=e.pk, **{f: getattr(prefill, f) for f in (
                "eq_kind", "eq_kind_other", "eq_brand", "eq_model", "eq_asset_code", "eq_serial", "eq_os", "eq_location")})

    old_status = ticket.status if ticket else ""
    old_assignee = ticket.assignee if ticket else None
    before = snapshot(ticket) if ticket else None  # before the form touches it
    form = TicketForm(request.POST or None, instance=ticket or Ticket(), initial=initial)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            new_status = form.cleaned_data.get("status", "")
            t = form.save_with_records(request.user)
            if ticket:
                changed = changes(before, snapshot(t))
                if changed:
                    WorkLogEntry.log_event(t, request.user, "edited", changes=changed)
                log_assignee(t, old_assignee, request.user)
            if new_status != old_status:
                t.status = old_status
                apply_status(t, new_status, request.user)
            src = Ticket.objects.filter(number=request.POST.get("link_from") or 0).first()
            if not ticket:
                WorkLogEntry.log_event(t, request.user, "created", **({"from": src.code} if src and src != t else {}))
            if src and src != t:
                link, made = TicketLink.objects.get_or_create(from_ticket=t, to_ticket=src, kind="follow_up")
                if made:
                    WorkLogEntry.log_event(src, request.user, "linked", kind="follow_up", code=t.code, inverse=True)
            _claim_attachments(t, t.description, t.observations)
        messages.success(request, _("Ticket %(code)s saved.") % {"code": t.code})
        return redirect(t)

    rid, eid = form["requester_id"].value(), form["equipment_id"].value()
    linked = {
        "requester": Collaborator.objects.filter(pk=rid).first() if str(rid or "").isdigit() else None,
        "equipment": Equipment.objects.filter(pk=eid).first() if str(eid or "").isdigit() else None,
    }
    duplicate_json = json.dumps(form.duplicate.form_data()) if form.duplicate else ""
    return render(request, "tickets/form.html", {
        "form": form, "ticket": ticket, "source": source, "linked": linked,
        "duplicate_json": duplicate_json, "suggestions": suggestions(),
        "same_name": [(c, json.dumps(c.form_data())) for c in form.same_name], "final_statuses": list(FINAL_STATUSES),
    })


# ---------------------------------------------------------------- detail

def _last_update(t):
    """When the ticket last changed, and by whom when the work log says: its own fields or its latest entry."""
    entry = t.log.select_related("author").order_by("-created_at").first()
    if entry and entry.created_at >= t.updated_at:
        return {"last_update": entry.created_at, "last_by": entry.author.name if entry.author else ""}
    return {"last_update": t.updated_at, "last_by": ""}


def ticket_peek(request, number):
    """The small card shown when the pointer rests on a link to a ticket."""
    t = get_object_or_404(Ticket.objects.select_related("assignee", "equipment"), number=number)
    return render(request, "tickets/_peek.html", {"t": t, **_last_update(t)})


def ticket_detail(request, number):
    t = get_object_or_404(Ticket.objects.select_related("assignee", "requester", "equipment", "closed_by"), number=number)
    return render(request, "tickets/detail.html", {
        "t": t,
        "entries": t.log.select_related("author"),
        **_last_update(t),
        "log_form": LogEntryForm(),
        "result_form": ObservationsForm(instance=t),
        "starred": t.starred_by.filter(pk=request.user.pk).exists(),
        "links_out": t.links_out.select_related("to_ticket"),
        "links_in": t.links_in.select_related("from_ticket"),
        **_file_context(t),
        "changes": t.changes(),
        "upload_max_bytes": settings.UPLOAD_MAX_BYTES, "upload_max_mb": settings.UPLOAD_MAX_BYTES // (1024 * 1024),
        "open_statuses": [(s, STATUS_LABELS[s]) for s in OPEN_STATUSES],
        "final_statuses": [(s, STATUS_LABELS[s]) for s, _l in STATUSES if s in FINAL_STATUSES],
        "link_kinds": TicketLink.KINDS,
        "articles": t.articles.all(),
        "suggested": Article.suggested_for(t),
        "other_articles": Article.objects.exclude(tickets=t).only("pk", "title").order_by("title"),
        "mentions": mentioned_in(t, request.user),
        "my_reminders": t.reminders.filter(owner=request.user).pending(),
        "reminder_form": new_reminder_form(t),
        "techs": _other_techs(t),
    })


def _other_techs(t):
    """The technicians to pick from on the ticket page; none when there is only one (then the buttons do)."""
    if t.is_closed:
        return []
    techs = list(User.objects.filter(is_active=True).order_by("display_name", "first_name", "username"))
    if t.assignee and t.assignee not in techs:
        techs.append(t.assignee)  # an account switched off since keeps showing as the current one
    return techs if len(techs) > 1 else []


@require_POST
def link_article(request, number):
    """Link a knowledge base article ("12 · Title" from the list, or the exact title). Closed tickets too:
    the link is kept on the article, the ticket's record doesn't change."""
    t = get_object_or_404(Ticket, number=number)
    value = request.POST.get("article", "").strip()
    pk = re.match(r"(\d+)\b", value)
    a = (Article.objects.filter(pk=int(pk.group(1))).first() if pk else None) \
        or Article.objects.filter(title__iexact=value).first()
    if a:
        if not a.tickets.filter(pk=t.pk).exists():
            a.tickets.add(t)
            WorkLogEntry.log_event(t, request.user, "article_linked", title=a.title)
    elif value:
        messages.error(request, _("No article called “%(title)s”.") % {"title": value})
    return redirect(t.get_absolute_url() + "#articles")


@require_POST
def unlink_article(request, number, pk):
    t = get_object_or_404(Ticket, number=number)
    a = get_object_or_404(Article, pk=pk)
    if a.tickets.filter(pk=t.pk).exists():
        a.tickets.remove(t)
        WorkLogEntry.log_event(t, request.user, "article_unlinked", title=a.title)
    return redirect(t.get_absolute_url() + "#articles")


MENTION_LIMIT = 8


def ticket_mention(request):
    """Tickets and articles to refer to from a Markdown editor: #T-0001, or a link to the article.

    The most recently changed first, until something is typed.
    """
    from knowledge.models import Article
    from knowledge.views import search_articles

    q = request.GET.get("q", "").strip()
    qs = Ticket.objects.order_by("-updated_at")
    number = request.GET.get("ticket", "")
    if number.isdigit():
        qs = qs.exclude(number=int(number))
    if q:
        num = q.upper().removeprefix("#").removeprefix("T-").lstrip("0")
        cond = Q(title__icontains=q) | Q(req_name__icontains=q) | Q(eq_asset_code__icontains=q)
        if num.isdigit():
            cond |= Q(number=int(num))
        qs = qs.filter(cond).order_by("-number")
    articles = search_articles(Article.objects.all(), q).order_by("-updated_at")
    return render(request, "tickets/_mention.html", {
        "tickets": qs[:MENTION_LIMIT], "articles": articles[:MENTION_LIMIT // 2], "q": q})


REUSE_LIMIT = 30
# Pasted files belong to the ticket they were pasted in, so they're left out of reused text.
FILE_MARKUP = re.compile(r"!?\[[^\]]*\]\(/files/[^)]*\)")


def reuse_text(request):
    """What was written before, to insert again: work log steps, or observations.

    Observations start with this ticket's own work log. Then texts from tickets of the same type of request
    come first, newest first. The same text is listed once.
    """
    kind, q = request.GET.get("kind"), request.GET.get("q", "").strip()
    number = request.GET.get("ticket", "")
    ticket = Ticket.objects.filter(number=number).first() if number.isdigit() else None
    category = request.GET.get("category") or (ticket.category if ticket else "")
    entries = WorkLogEntry.objects.filter(is_event=False, text__icontains=q).select_related("ticket")
    found = []  # (text, ticket, is this ticket's own work log)
    if kind == "observations":
        if ticket:
            found += [(e.text, ticket, True) for e in entries.filter(ticket=ticket)]
        earlier = Ticket.objects.filter(observations__icontains=q).exclude(observations="")
        if ticket:
            earlier = earlier.exclude(pk=ticket.pk)
        others = [(t.observations, t, False) for t in earlier.order_by("-updated_at")[:300]]
    else:
        others = [(e.text, e.ticket, False) for e in entries[:300]]
    found += sorted(others, key=lambda item: item[1].category != category)
    items, seen = [], set()
    for text, source, own in found:
        text = FILE_MARKUP.sub("", text).strip()
        key = " ".join(text.split()).casefold()
        if key and key not in seen:
            seen.add(key)
            items.append({"text": text, "ticket": source, "own": own})
    return render(request, "tickets/_reuse.html", {"items": items[:REUSE_LIMIT], "q": q})


@require_POST
def add_log(request, number):
    t = get_object_or_404(Ticket, number=number)
    form = LogEntryForm(request.POST)
    if t.is_closed or not form.is_valid():
        return HttpResponseBadRequest(_("The entry could not be saved."))
    entry = form.save(commit=False)
    entry.ticket, entry.author = t, request.user
    entry.save()
    _claim_attachments(t, entry.text)
    return render(request, "tickets/_log_entry.html", {"e": entry, "t": t})


def edit_log(request, number, pk):
    """Inline edit of a work log entry while the ticket is open. Old text is kept in history."""
    t = get_object_or_404(Ticket, number=number)
    entry = get_object_or_404(WorkLogEntry, pk=pk, ticket=t, is_event=False)
    if t.is_closed:
        return HttpResponseBadRequest(_("This ticket is closed."))
    if request.method == "GET" and request.GET.get("cancel"):
        return render(request, "tickets/_log_entry.html", {"e": entry, "t": t})
    if request.method == "POST":
        old_text, old_minutes = entry.text, entry.minutes
        form = LogEntryForm(request.POST, instance=entry)
        if not form.is_valid():
            return render(request, "tickets/_log_edit.html", {"e": entry, "t": t, "form": form})
        if (form.cleaned_data["text"], form.cleaned_data["minutes"]) != (old_text, old_minutes):
            new = form.save(commit=False)
            new.history = new.history + [{"text": old_text, "minutes": old_minutes, "edited_at": timezone.now().isoformat()}]
            new.edited_at = timezone.now()
            new.save()
            _claim_attachments(t, new.text)
            entry = new
        return render(request, "tickets/_log_entry.html", {"e": entry, "t": t})
    return render(request, "tickets/_log_edit.html", {"e": entry, "t": t, "form": LogEntryForm(instance=entry)})


@require_POST
def assign(request, number):
    """Assign to me, to another technician, or to nobody, from the ticket page."""
    t = get_object_or_404(Ticket.objects.select_related("assignee"), number=number)
    value = request.POST.get("to", request.POST.get("assignee", ""))
    if value == "me":
        new = request.user
    elif value == "":
        new = None
    else:
        new = User.objects.filter(is_active=True, pk=value).first() if value.isdigit() else None
        if new is None:
            return HttpResponseBadRequest(_("That technician could not be found."))
    if t.is_closed:
        return HttpResponseBadRequest(_("A closed ticket can't change technician."))
    old = t.assignee
    if (new.pk if new else None) != t.assignee_id:
        with transaction.atomic():
            t.assignee = new
            t.save(update_fields=["assignee"])
            log_assignee(t, old, request.user)
        if new:
            messages.success(request, _("Assigned to %(name)s.") % {"name": new.name})
        else:
            messages.success(request, _("No technician now."))
    return redirect(t)


@require_POST
def set_status(request, number):
    t = get_object_or_404(Ticket, number=number)
    status = request.POST.get("status", "")
    has_text = "observations" in request.POST
    if t.is_closed or (status not in STATUS_LABELS and not (has_text and not status)):
        return HttpResponseBadRequest(_("The result could not be changed."))
    with transaction.atomic():
        if has_text:
            text = request.POST["observations"].strip()
            if text != t.observations:
                WorkLogEntry.log_event(t, request.user, "observations")
            t.observations = text
            t.save()
            _claim_attachments(t, t.observations)
        if status:
            apply_status(t, status, request.user)
    if not t.is_closed:
        messages.success(request, _("Result saved."))
    else:
        messages.success(request, _("Ticket closed. Print the form, get it signed and attach the signed copy."))
    return redirect(t)


@require_POST
def toggle_star(request, number):
    t = get_object_or_404(Ticket, number=number)
    if t.starred_by.filter(pk=request.user.pk).exists():
        t.starred_by.remove(request.user)
        starred = False
    else:
        t.starred_by.add(request.user)
        starred = True
    return render(request, "tickets/_star.html", {"t": t, "starred": starred})


@require_POST
def add_link(request, number):
    t = get_object_or_404(Ticket, number=number)
    raw = request.POST.get("other", "").upper().removeprefix("#").removeprefix("T-").lstrip("0")
    other = Ticket.objects.filter(number=int(raw)).first() if raw.isdigit() else None
    kind = request.POST.get("kind", "related")
    if not other or other == t or kind not in dict(TicketLink.KINDS):
        messages.error(request, _("Ticket not found."))
        return redirect(t)
    link, created = TicketLink.objects.get_or_create(from_ticket=t, to_ticket=other, kind=kind)
    if created and kind != "solves":  # "solves" has its own entries, below and in solve_by_link
        log_link(link, request.user, "linked")
    if kind == "solves":
        if solve_by_link(other, t, request.user):
            messages.success(request, _("%(code)s is closed as solved by this ticket.") % {"code": other.code})
        else:
            messages.info(request, _("%(code)s was already closed; it is only linked.") % {"code": other.code})
        if created:
            WorkLogEntry.log_event(t, request.user, "solves", code=other.code)
    return redirect(t)


def solve_by_link(other, solver, user):
    """Close `other` as solved by `solver`, back-dated to when `solver` was closed (now, if it is still open).
    A ticket that is already closed stays as it was."""
    if other.is_closed:
        return False
    other.status = "solved"
    other.closed_at = solver.closed_at if solver.is_closed and solver.closed_at else timezone.now()
    other.closed_by = user
    if solver.is_closed and solver.end_date:
        other.end_date, other.end_time = solver.end_date, solver.end_time
    elif not other.end_date:
        local = timezone.localtime(other.closed_at)
        other.end_date, other.end_time = local.date(), local.time().replace(second=0, microsecond=0)
    other.save()
    WorkLogEntry.objects.create(ticket=other, author=user, is_event=True, event="solved_by", event_data={"code": solver.code},
                                text=WorkLogEntry.sentence("solved_by", {"code": solver.code}), created_at=other.closed_at)
    return True


@require_POST
def remove_link(request, number, pk):
    t = get_object_or_404(Ticket, number=number)
    link = TicketLink.objects.filter(pk=pk).filter(Q(from_ticket=t) | Q(to_ticket=t)).select_related("from_ticket", "to_ticket").first()
    if link:
        link.delete()
        log_link(link, request.user, "unlinked")
    return redirect(t)


def log_link(link, user, event):
    """A link added or removed, in both tickets' work logs: each reads it its own way."""
    WorkLogEntry.log_event(link.from_ticket, user, event, kind=link.kind, code=link.to_ticket.code, inverse=False)
    WorkLogEntry.log_event(link.to_ticket, user, event, kind=link.kind, code=link.from_ticket.code, inverse=True)


# One colour a group, by its number: the same hues as the upload dialog (static/js/app.js GROUP_HUES).
GROUP_HUES = [210, 30, 150, 285, 345, 85, 185, 255, 5, 120]

def _file_context(t):
    """§6 of a ticket: its files and groups in the user's order (newest on top until moved), each group with
    its files in order ("file 2 of 3")."""
    files = list(t.attachments.select_related("tag", "group__tag", "uploaded_by"))
    items, seen = [], {}
    for a in files:
        if a.group_id is None:
            items.append({"file": a, "order": a.order, "at": a.uploaded_at})
        elif a.group_id in seen:
            seen[a.group_id]["files"].append(a)
        else:
            seen[a.group_id] = {"group": a.group, "files": [a], "order": a.group.order, "at": a.group.created_at}
            items.append(seen[a.group_id])
    for item in seen.values():
        item["files"].sort(key=lambda f: (f.position, f.pk))
        for n, f in enumerate(item["files"], 1):
            f.number, f.of = n, len(item["files"])
    items.sort(key=lambda i: (i["order"], -i["at"].timestamp()))
    # Groups are numbered as they come in the list: "Group 2 · File 3 of 5".
    number = 0
    for item in items:
        if "group" in item:
            number += 1
            item["number"] = number
            item["hue"] = GROUP_HUES[(number - 1) % len(GROUP_HUES)]
            for f in item["files"]:
                f.group_number = number
    return {"files": files, "file_items": items, "file_groups_count": number, "file_tags": FileTag.objects.all(),
            "tag_swatches": FileTag.SWATCHES, "new_tag_hue": FileTag.free_hue()}


def _top_order(t):
    """The order value that puts something above all of the ticket's files and groups."""
    orders = [*t.attachments.filter(group=None).values_list("order", flat=True), *t.file_groups.values_list("order", flat=True)]
    return min(orders, default=0)


def _chosen_tag(request):
    """The tag a form asks for: one there is (tag=<id>), a new one (tag=new, with tag_name and tag_hue), or none."""
    choice = request.POST.get("tag", "")
    if choice.isdigit():
        return FileTag.objects.filter(pk=choice).first()
    if choice == "new":
        hue = request.POST.get("tag_hue", "")
        return FileTag.named(request.POST.get("tag_name", ""), int(hue) if hue.isdigit() else None)
    return None


@require_POST
def upload_file(request, number):
    """Attach files to the ticket. With several, the dialog may send for each (in the order chosen) a name, a
    description and a group (group=1, 2… puts the files with the same number together; empty: on its own).
    grouped=1 puts them all in one group. A tag chosen goes on each group and each single file.
    After closing, only the signed form can still be added."""
    t = get_object_or_404(Ticket, number=number)
    kind = "signed_form" if request.POST.get("kind") == "signed_form" else "file"
    files = request.FILES.getlist("file")
    big = [f.name for f in files if f.size > settings.UPLOAD_MAX_BYTES]
    if not files:
        messages.error(request, _("Choose a file first."))
    elif t.is_closed and kind != "signed_form":
        messages.error(request, _("This ticket is closed."))
    elif big:
        messages.error(request, _("Too large (over %(mb)s MB): %(names)s") % {
            "mb": settings.UPLOAD_MAX_BYTES // (1024 * 1024), "names": ", ".join(big)})
    else:
        def nth(field, i):
            values = request.POST.getlist(field)
            return values[i] if i < len(values) else ""

        tag = _chosen_tag(request)
        if len(files) > 1 and request.POST.get("grouped") == "1":
            places = ["1"] * len(files)
        else:
            places = [nth("group", i).strip() if len(files) > 1 else "" for i in range(len(files))]
        counts = {}
        for p in places:
            if p:
                counts[p] = counts.get(p, 0) + 1
        places = [p if p and counts[p] > 1 else "" for p in places]  # a group of one is just a file
        n_items = len({p for p in places if p}) + places.count("")
        group_names = {}
        for pair in request.POST.getlist("group_name"):
            key, _sep, name = pair.partition(":")
            group_names[key] = " ".join(name.split())[:120]
        order = _top_order(t) - n_items
        groups, positions = {}, {}
        with transaction.atomic():
            for i, f in enumerate(files):
                att = Attachment.from_upload(f, request.user, ticket=t, kind=kind)
                if nth("name", i).strip():
                    att.rename(nth("name", i))
                att.description = nth("description", i).strip()[:2000]
                place = places[i]
                if place:
                    if place not in groups:
                        groups[place] = FileGroup.objects.create(ticket=t, tag=tag, order=order, name=group_names.get(place, ""))
                        order += 1
                    positions[place] = positions.get(place, 0) + 1
                    att.group, att.position = groups[place], positions[place]
                else:
                    att.tag, att.order = tag, order
                    order += 1
                att.save()
                transaction.on_commit(lambda att=att: previews.warm(att))
        if kind == "signed_form":
            WorkLogEntry.log_event(t, request.user, "signed_form")
        else:
            names = [a.name for a in t.attachments.order_by("-id")[:len(files)]][::-1]
            WorkLogEntry.log_event(t, request.user, "files_added", n=len(files), names=names[:3])
        if kind == "signed_form":
            messages.success(request, _("Signed form attached."))
        elif len(groups) == 1 and sum(positions.values()) == len(files):
            messages.success(request, _("%(n)s files attached as a group.") % {"n": len(files)})
        else:
            messages.success(request, _("File attached.") if len(files) == 1 else _("%(n)s files attached.") % {"n": len(files)})
    return redirect(f"{t.get_absolute_url()}#files")


@require_POST
def edit_files(request, number):
    """A file's name, description and tag, or a group's name and tag (target=file-<pk> or group-<pk>). The tag is one there
    is, a new one, or none (tag=""). The original file name always stays as it came."""
    t = get_object_or_404(Ticket, number=number)
    what, _sep, pk = request.POST.get("target", "").partition("-")
    model = {"file": Attachment, "group": FileGroup}.get(what)
    if not model or not pk.isdigit():
        return HttpResponseBadRequest()
    target = get_object_or_404(model, pk=pk, ticket=t)
    tag = _chosen_tag(request)
    if request.POST.get("tag") == "new" and not tag:
        messages.error(request, _("Type a name for the new tag."))
        return redirect(f"{t.get_absolute_url()}#files")
    target.tag = tag
    fields = ["tag"]
    if model is FileGroup and "name" in request.POST:
        target.name = " ".join(request.POST["name"].split())[:120]
        fields.append("name")
    if model is Attachment:
        if "name" in request.POST:
            old_name = target.name
            target.rename(request.POST["name"])
            fields.append("display_name")
            if target.name != old_name:
                WorkLogEntry.log_event(t, request.user, "file_renamed", before=old_name, after=target.name)
        if "description" in request.POST:
            target.description = request.POST["description"].strip()[:2000]
            fields.append("description")
    target.save(update_fields=fields)
    return redirect(f"{t.get_absolute_url()}#files")


@require_POST
def order_files(request, number):
    """The order of the ticket's files and groups, as the user dragged them: item=file-<pk> or group-<pk>, top to
    bottom; and for a group, in=<group pk>:<file pk> in its order."""
    t = get_object_or_404(Ticket, number=number)
    with transaction.atomic():
        for i, item in enumerate(request.POST.getlist("item")):
            what, _sep, pk = item.partition("-")
            if pk.isdigit() and what == "file":
                t.attachments.filter(pk=pk, group=None).update(order=i)
            elif pk.isdigit() and what == "group":
                t.file_groups.filter(pk=pk).update(order=i)
        places = {}
        for pair in request.POST.getlist("in"):
            g, _sep, f = pair.partition(":")
            if g.isdigit() and f.isdigit():
                places[g] = places.get(g, 0) + 1
                t.attachments.filter(pk=f, group_id=g).update(position=places[g])
    return HttpResponse(status=204)


@require_POST
def ungroup_files(request, number, pk):
    """Split a group back into single files. Its tag goes on each of them."""
    t = get_object_or_404(Ticket, number=number)
    group = get_object_or_404(FileGroup, pk=pk, ticket=t)
    with transaction.atomic():
        WorkLogEntry.log_event(t, request.user, "group_separated", name=group.name)
        group.files.update(group=None, position=0, tag=group.tag)
        group.delete()
    return redirect(f"{t.get_absolute_url()}#files")


@require_POST
def delete_file(request, number, pk):
    t = get_object_or_404(Ticket, number=number)
    att = get_object_or_404(Attachment, pk=pk, ticket=t)
    if t.is_closed:
        messages.error(request, _("This ticket is closed."))
    else:
        group = att.group
        WorkLogEntry.log_event(t, request.user, "file_removed", name=att.name)
        att.delete()
        if group and not group.files.exists():
            group.delete()
    return redirect(f"{t.get_absolute_url()}#files")


def print_form(request, number):
    """The paper form, filled in. Always in Portuguese, like the official form."""
    t = get_object_or_404(Ticket.objects.select_related("assignee"), number=number)
    with translation.override("pt"):
        return _render_print(request, t)


def _render_print(request, t):
    response = render(request, "tickets/print.html", {
        "t": t,
        "entries": t.log.filter(is_event=False).order_by("created_at"),
        "statuses": STATUSES,
        "categories": Ticket._meta.get_field("category").choices,
        "kinds": Ticket._meta.get_field("eq_kind").choices,
        "priorities": Ticket._meta.get_field("priority").choices,
    })
    return response


def overview(request):
    """Overview: statistics for a period (tickets/stats.py)."""
    from . import stats

    data = stats.overview(request.GET.get("p", "12m"), getattr(request.user, "week_start", "mon"))
    data["chart"] = stats.line_chart(data["series"])
    return render(request, "tickets/overview.html", data)

