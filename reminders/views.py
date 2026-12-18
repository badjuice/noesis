from datetime import datetime, timedelta

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from tickets.models import Ticket

from .forms import ReminderForm
from .models import Reminder
from .templatetags.reminders import START_OF_DAY

DONE_SHOWN = 20


def _back(request, default="reminder_list"):
    """Back to the page the action came from (dashboard, ticket, list)."""
    nxt = request.POST.get("next") or request.GET.get("next")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return redirect(nxt)
    return redirect(default)


def new_form(ticket=None):
    """An empty reminder form, set to tomorrow at the start of the working day."""
    due = datetime.combine(timezone.localdate() + timedelta(days=1), START_OF_DAY)
    return ReminderForm(initial={"due_at": due}, ticket=ticket, prefix="reminder")


def reminder_list(request):
    mine = Reminder.objects.filter(owner=request.user).select_related("ticket")
    form = new_form()
    if request.method == "POST":
        ticket = Ticket.objects.filter(number=request.POST.get("ticket") or 0).first()
        form = ReminderForm(request.POST, ticket=ticket, prefix="reminder")
        if form.is_valid():
            r = form.save(commit=False)
            r.owner, r.ticket = request.user, ticket
            r.save()
            messages.success(request, _("Reminder set for %(when)s.") % {
                "when": timezone.localtime(r.due_at).strftime("%d/%m/%Y %H:%M")})
            return _back(request)
        if request.POST.get("next"):
            messages.error(request, " ".join(e for errs in form.errors.values() for e in errs))
            return _back(request)
    now = timezone.now()
    return render(request, "reminders/list.html", {
        "form": form,
        "overdue": mine.pending().filter(due_at__lte=now),
        "upcoming": mine.pending().filter(due_at__gt=now),
        "done": mine.filter(done_at__isnull=False).order_by("-done_at")[:DONE_SHOWN],
    })


def reminder_edit(request, pk):
    r = get_object_or_404(Reminder, pk=pk, owner=request.user)
    form = ReminderForm(request.POST or None, instance=r, prefix="reminder")
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Reminder saved."))
        return redirect("reminder_list")
    return render(request, "reminders/edit.html", {"form": form, "r": r})


@require_POST
def reminder_done(request, pk):
    r = get_object_or_404(Reminder, pk=pk, owner=request.user)
    r.done_at = None if r.done_at else timezone.now()
    r.save(update_fields=["done_at"])
    return _back(request)


@require_POST
def reminder_snooze(request, pk):
    """Tomorrow, at the same time of day."""
    r = get_object_or_404(Reminder, pk=pk, owner=request.user)
    r.due_at = timezone.make_aware(datetime.combine(timezone.localdate() + timedelta(days=1),
                                                    timezone.localtime(r.due_at).time()))
    r.done_at = None
    r.save(update_fields=["due_at", "done_at"])
    messages.success(request, _("Moved to tomorrow."))
    return _back(request)


@require_POST
def reminder_delete(request, pk):
    get_object_or_404(Reminder, pk=pk, owner=request.user).delete()
    messages.success(request, _("Reminder deleted."))
    return _back(request)
