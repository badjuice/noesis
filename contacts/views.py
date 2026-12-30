import json

from django.contrib import messages
from django.db import transaction
from django.db.models import Count, F, Q, Value
from django.db.models.functions import NullIf
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from common.lists import Folded, chosen_sort, chosen_view, sort_by, sort_options
from common.suggest import suggestions
from tickets.models import FINAL_STATUSES, refresh_open_tickets

from .forms import CollaboratorForm, EmailFormSet, PhoneFormSet
from .models import Collaborator

# The list scrolls; past this many, typing a few letters is quicker.
PICKER_LIMIT = 50


def search_contacts(qs, q):
    if not q:
        return qs
    return qs.filter(
        Q(name__icontains=q) | Q(department__icontains=q) | Q(role__icontains=q)
        | Q(phones__number__icontains=q) | Q(emails__address__icontains=q)
    ).distinct()


# How the contacts list can be ordered: key → (label, first direction, expressions).
CONTACT_SORTS = {
    "name": (gettext_lazy("Name"), "", lambda: [Folded("name")]),
    "department": (gettext_lazy("Department / service"), "", lambda: [Folded(NullIf("department", Value(""))), Folded("name")]),
    "office": (gettext_lazy("Office"), "", lambda: [Folded(NullIf("office", Value(""))), Folded("name")]),
    "open": (gettext_lazy("Open tickets"), "-", lambda: [F("open_tickets"), Folded("name")]),
    "updated": (gettext_lazy("Last updated"), "-", lambda: [F("updated_at")]),
}


def contact_list(request):
    q = request.GET.get("q", "").strip()
    archived = request.GET.get("archived") == "1"
    qs = search_contacts(Collaborator.objects.filter(archived=archived), q).prefetch_related("phones", "emails")
    qs = qs.annotate(open_tickets=Count("tickets", filter=~Q(tickets__status__in=FINAL_STATUSES), distinct=True))
    qs, sort = sort_by(qs, chosen_sort(request, "contacts", CONTACT_SORTS), CONTACT_SORTS, "name", "pk")
    template = "contacts/_results.html" if request.headers.get("HX-Request") else "contacts/list.html"
    return render(request, template, {"contacts": qs, "q": q, "archived": archived, "view": chosen_view(request, "contacts"),
                                      "sort": sort, "sort_options": sort_options(CONTACT_SORTS)})


def contact_detail(request, pk):
    c = get_object_or_404(Collaborator.objects.prefetch_related("phones", "emails"), pk=pk)
    return render(request, "contacts/detail.html", {
        "c": c,
        "tickets": c.tickets.all()[:50],
        "helped_on": c.helped_on.all()[:50],
        "equipment": c.equipment.filter(archived=False),
    })


def contact_edit(request, pk=None):
    c = get_object_or_404(Collaborator, pk=pk) if pk else Collaborator()
    form = CollaboratorForm(request.POST or None, instance=c, initial=None if pk else {"phone_prefix": request.user.phone_prefix})
    phones = PhoneFormSet(request.POST or None, instance=c, prefix="phones")
    emails = EmailFormSet(request.POST or None, instance=c, prefix="emails")
    if request.method == "POST" and form.is_valid() and phones.is_valid() and emails.is_valid():
        with transaction.atomic():
            c = form.save()
            phones.instance = emails.instance = c
            phones.save()
            emails.save()
            refresh_open_tickets(collaborator=c, closed_too=form.cleaned_data.get("fix_closed"))
        messages.success(request, _("Contact saved."))
        return redirect(c)
    closed = c.tickets.closed().count() if c.pk else 0
    return render(request, "contacts/form.html", {"form": form, "phones": phones, "emails": emails, "c": c, "closed": closed,
                                                  "suggestions": suggestions()})


@require_POST
def contact_archive(request, pk):
    c = get_object_or_404(Collaborator, pk=pk)
    c.archived = not c.archived
    c.save(update_fields=["archived"])
    messages.success(request, _("Contact archived.") if c.archived else _("Contact restored."))
    return redirect(c)


def contact_picker(request):
    """Results for the ticket form's requester picker: every contact until something is typed."""
    q = request.GET.get("q", "").strip()
    qs = search_contacts(Collaborator.objects.filter(archived=False), q).prefetch_related("phones", "emails")[:PICKER_LIMIT]
    items = [(c, json.dumps(c.form_data())) for c in qs]
    return render(request, "contacts/_picker.html", {"items": items, "q": q})
