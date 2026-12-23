import json

from django.contrib import messages
from django.db import transaction
from django.db.models import Case, F, IntegerField, Q, Value, When
from django.db.models.functions import NullIf
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from common.lists import Folded, chosen_sort, chosen_view, rank, sort_by, sort_options
from common.suggest import suggestions
from tickets.models import refresh_open_tickets

from .forms import EquipmentForm, LinkFormSet
from .models import KINDS, Equipment


def search_equipment(qs, q):
    if not q:
        return qs
    return qs.filter(
        Q(asset_code__icontains=q) | Q(serial__icontains=q) | Q(brand__icontains=q) | Q(model__icontains=q)
        | Q(alias__icontains=q)
        | Q(location__icontains=q) | Q(assigned_to__name__icontains=q)
    )


# How the inventory can be ordered: key → (label, first direction, expressions).
EQUIPMENT_SORTS = {
    "kind": (gettext_lazy("Type"), "", lambda: [rank("kind", KINDS), Folded("brand"), Folded("model")]),
    "make": (gettext_lazy("Brand and model"), "", lambda: [Folded(NullIf("brand", Value(""))), Folded("model")]),
    "asset": (gettext_lazy("N.º Património"), "", lambda: [NullIf("asset_code", Value(""))]),
    "location": (gettext_lazy("Location"), "", lambda: [Folded(NullIf("location", Value("")))]),
    "user": (gettext_lazy("Used by"), "", lambda: [Folded("assigned_to__name")]),
    "status": (gettext_lazy("Status"), "", lambda: [rank("status", Equipment.STATUSES)]),
    "updated": (gettext_lazy("Last updated"), "-", lambda: [F("updated_at")]),
}


def equipment_list(request):
    q = request.GET.get("q", "").strip()
    kind = request.GET.get("kind", "")
    status = request.GET.get("status", "")
    archived = request.GET.get("archived") == "1"
    qs = search_equipment(Equipment.objects.filter(archived=archived).select_related("assigned_to"), q)
    if kind:
        qs = qs.filter(kind=kind)
    if status:
        qs = qs.filter(status=status)
    qs, sort = sort_by(qs, chosen_sort(request, "inventory", EQUIPMENT_SORTS), EQUIPMENT_SORTS, "kind", "pk")
    context = {"items": qs, "q": q, "kind": kind, "status": status, "archived": archived,
               "kinds": KINDS, "statuses": Equipment.STATUSES, "view": chosen_view(request, "inventory"),
               "sort": sort, "sort_options": sort_options(EQUIPMENT_SORTS)}
    template = "inventory/_results.html" if request.headers.get("HX-Request") else "inventory/list.html"
    return render(request, template, context)


def equipment_detail(request, pk):
    e = get_object_or_404(Equipment.objects.select_related("assigned_to"), pk=pk)
    return render(request, "inventory/detail.html", {"e": e, "tickets": e.tickets.all()[:50]})


def equipment_edit(request, pk=None):
    e = get_object_or_404(Equipment, pk=pk) if pk else Equipment()
    form = EquipmentForm(request.POST or None, instance=e)
    links = LinkFormSet(request.POST or None, instance=e, prefix="links")
    if request.method == "POST" and form.is_valid() and links.is_valid():
        with transaction.atomic():
            e = form.save()
            links.instance = e
            links.save()
            refresh_open_tickets(equipment=e, closed_too=form.cleaned_data.get("fix_closed"))
        messages.success(request, _("Equipment saved."))
        return redirect(e)
    closed = e.tickets.closed().count() if e.pk else 0
    return render(request, "inventory/form.html", {"form": form, "links": links, "e": e, "closed": closed,
                                                   "suggestions": suggestions()})


@require_POST
def equipment_archive(request, pk):
    e = get_object_or_404(Equipment, pk=pk)
    e.archived = not e.archived
    e.save(update_fields=["archived"])
    messages.success(request, _("Equipment archived.") if e.archived else _("Equipment restored."))
    return redirect(e)


def equipment_picker(request):
    """Results for the ticket form's equipment picker. The requester's own devices come first."""
    q = request.GET.get("q", "").strip()
    requester = request.GET.get("requester") or None
    qs = Equipment.objects.filter(archived=False).select_related("assigned_to").prefetch_related("assigned_to__phones", "assigned_to__emails")
    if q:
        qs = search_equipment(qs, q)
    elif requester:
        qs = qs.filter(assigned_to_id=requester)
    else:
        qs = qs.none()
    if requester:
        qs = qs.annotate(mine=Case(When(assigned_to_id=requester, then=Value(0)), default=Value(1), output_field=IntegerField())).order_by("mine", "brand")
    items = []
    for e in qs[:8]:
        data = e.form_data()
        if e.assigned_to and not e.assigned_to.archived:
            data["user"] = e.assigned_to.form_data()  # fills in the requester when that's still empty
        items.append((e, json.dumps(data)))
    return render(request, "inventory/_picker.html", {"items": items, "q": q})
