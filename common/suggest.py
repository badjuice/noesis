"""Values typed before, offered again as suggestions (<datalist>) so nothing is typed twice."""
from contacts.models import Collaborator
from inventory.models import Equipment


def unique_values(*querysets):
    """Values once each, ignoring case and extra spaces, in alphabetical order."""
    seen = {}
    for qs in querysets:
        for value in qs:
            value = " ".join((value or "").split())
            if value:
                seen.setdefault(value.casefold(), value)
    return [seen[k] for k in sorted(seen)]


def suggestions():
    people, devices = Collaborator.objects.order_by(), Equipment.objects.order_by()
    models = {}
    for brand, model, kind in devices.exclude(model="").values_list("brand", "model", "kind").distinct():
        models.setdefault(model.casefold(), {"model": model, "brand": brand, "kind": kind})
    col = lambda qs, f: qs.values_list(f, flat=True).distinct()  # noqa: E731
    return {
        "departments": unique_values(col(people, "department")),
        "roles": unique_values(col(people, "role")),
        "offices": unique_values(col(people, "office")),
        "brands": unique_values(col(devices, "brand")),
        "models": [models[k] for k in sorted(models)],
        "systems": unique_values(col(devices, "operating_system")),
        "locations": unique_values(col(devices, "location"), col(people, "office")),
    }
