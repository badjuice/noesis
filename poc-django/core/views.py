"""Views for the proof of concept.

Every view that HTMX calls returns a small HTML fragment instead of a full page.
"""
import markdown as md
from django.db.models import Q
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Technician, Ticket, WorkLogEntry

FILTERS = [
    ("all", "All"),
    ("mine", "Mine"),
    ("assigned", "Assigned"),
    ("unassigned", "Unassigned"),
    ("starred", "Starred"),
    ("open", "Open"),
    ("closed", "Closed"),
]
FINAL = list(Ticket.FINAL_STATUSES)


def _me():
    return Technician.objects.order_by("id").first()


def render_markdown(text):
    # Escape raw HTML so pasted text can't inject markup.
    return md.markdown(text.replace("<", "&lt;"), extensions=["fenced_code", "tables", "sane_lists"])


def dashboard(request):
    me = _me()
    open_qs = Ticket.objects.exclude(status__in=FINAL)
    closed = Ticket.objects.filter(status__in=FINAL, closed_at__isnull=False)
    hours = [(t.closed_at - t.opened_at).total_seconds() / 3600 for t in closed]
    avg = sum(hours) / len(hours) if hours else 0
    context = {
        "stats": [
            ("Open tickets", open_qs.count(), "open"),
            ("Unassigned", open_qs.filter(assignee__isnull=True).count(), "unassigned"),
            ("Awaiting part", open_qs.filter(status="awaiting_part").count(), "open"),
            ("Avg. time to close", f"{avg:.1f} h", "closed"),
        ],
        "my_open": open_qs.filter(assignee=me).select_related("requester")[:5],
        "recent": WorkLogEntry.objects.select_related("ticket", "author")[:6],
    }
    return render(request, "dashboard.html", context)


def ticket_list(request):
    f = request.GET.get("f", "all")
    q = request.GET.get("q", "").strip()
    qs = Ticket.objects.select_related("requester", "assignee", "equipment")
    me = _me()
    qs = {
        "mine": qs.filter(assignee=me),
        "assigned": qs.filter(assignee__isnull=False),
        "unassigned": qs.filter(assignee__isnull=True),
        "starred": qs.filter(starred=True),
        "open": qs.exclude(status__in=FINAL),
        "closed": qs.filter(status__in=FINAL),
    }.get(f, qs)
    if q:
        num = q.upper().removeprefix("#").removeprefix("T-").lstrip("0")
        cond = Q(title__icontains=q) | Q(requester__name__icontains=q)
        if num.isdigit():
            cond |= Q(number=int(num))
        qs = qs.filter(cond)
    context = {"tickets": qs, "filters": FILTERS, "active": f, "q": q}
    # HTMX asks only for the rows; a normal visit gets the full page.
    template = "tickets/_rows.html" if request.headers.get("HX-Request") else "tickets/list.html"
    return render(request, template, context)


def ticket_detail(request, number):
    ticket = get_object_or_404(Ticket.objects.select_related("requester", "equipment", "assignee"), number=number)
    entries = ticket.log.select_related("author")
    for e in entries:
        e.html = render_markdown(e.text)
    return render(
        request,
        "tickets/detail.html",
        {"t": ticket, "entries": entries, "statuses": Ticket.STATUSES[1:], "final": FINAL,
         "description_html": render_markdown(ticket.description)},
    )


@require_POST
def add_log(request, number):
    ticket = get_object_or_404(Ticket, number=number)
    text = request.POST.get("text", "").strip()
    if ticket.is_closed or not text:
        return HttpResponseBadRequest("Closed ticket or empty entry")
    minutes = request.POST.get("minutes") or None
    entry = WorkLogEntry.objects.create(ticket=ticket, author=_me(), text=text, minutes=minutes)
    entry.html = render_markdown(entry.text)
    return render(request, "tickets/_log_entry.html", {"e": entry})


@require_POST
def set_status(request, number):
    ticket = get_object_or_404(Ticket, number=number)
    if ticket.is_closed:
        return HttpResponseBadRequest("Ticket is closed")
    new = request.POST.get("status", "")
    if new not in dict(Ticket.STATUSES) or new == ticket.status:
        return HttpResponse(status=204)
    ticket.status = new
    if ticket.is_closed:
        ticket.closed_at = timezone.now()
    ticket.save()
    label = dict(Ticket.STATUSES)[new]
    entry = WorkLogEntry.objects.create(ticket=ticket, author=_me(), text=f"Status → **{label}**", is_status_change=True)
    entry.html = render_markdown(entry.text)
    # A final status locks the page, so tell HTMX to reload it.
    response = render(request, "tickets/_status_changed.html", {"t": ticket, "e": entry})
    if ticket.is_closed:
        response["HX-Refresh"] = "true"
    return response


@require_POST
def toggle_star(request, number):
    ticket = get_object_or_404(Ticket, number=number)
    ticket.starred = not ticket.starred
    ticket.save(update_fields=["starred"])
    return render(request, "tickets/_star.html", {"t": ticket})


@require_POST
def markdown_preview(request):
    return HttpResponse(render_markdown(request.POST.get("text", "")) or '<p class="text-muted">Nothing to preview.</p>')
