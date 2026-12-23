"""How a list is shown (a table or cards, remembered per list in the session) and how it is ordered."""

import unicodedata

from django.db.models import CharField, Func

VIEWS = ("list", "cards")


def chosen_view(request, name):
    """The view asked for in ?view=, remembered for next time; else the one last chosen; else the table."""
    key = f"view_{name}"
    view = request.GET.get("view")
    if view in VIEWS:
        request.session[key] = view
        return view
    return request.session.get(key, "list")


def rank(field, choices):
    """Order a choice field as its choices are listed."""
    from django.db.models import Case, IntegerField, Value, When

    return Case(*(When(**{field: key}, then=Value(i)) for i, (key, _label) in enumerate(choices)),
                default=Value(-1), output_field=IntegerField())


def chosen_sort(request, name, keys):
    """The sort asked for in ?sort=, remembered for next time; else the one last chosen; else ""."""
    key = f"sort_{name}"
    sort = request.GET.get("sort")
    if sort is not None and sort.lstrip("-") in keys:
        request.session[key] = sort
        return sort
    return request.session.get(key, "")


def sort_by(qs, sort, sorts, default, *ties):
    """Order qs by ?sort= ("name", or "-name" for descending), one of sorts' keys; else by default.

    sorts maps a key to (label, first direction "" or "-", a function giving the expressions to order by).
    Returns the ordered queryset and the sort in use."""
    key = sort.lstrip("-")
    if key not in sorts:
        sort, key = default, default.lstrip("-")
    desc = sort.startswith("-")
    by = [e.desc(nulls_last=True) if desc else e.asc(nulls_last=True) for e in sorts[key][2]()]
    return qs.order_by(*by, *ties), sort


def sort_options(sorts):
    """(key, label, first direction) for the sort picker (components/sort_pick.html)."""
    return [(key, label, first) for key, (label, first, _exprs) in sorts.items()]


def fold(text):
    """Lowercase, without accents: "Élio" sorts with "elio", not after "z"."""
    if text is None:
        return None
    text = unicodedata.normalize("NFKD", str(text).casefold())
    return "".join(c for c in text if not unicodedata.combining(c))


class Folded(Func):
    """Text to sort by: lowercase and, on SQLite, without accents (on other databases, lowercase)."""

    function = "LOWER"
    output_field = CharField()

    def as_sqlite(self, compiler, connection, **extra):
        connection.ensure_connection()
        connection.connection.create_function("NOESIS_FOLD", 1, fold, deterministic=True)
        return super().as_sql(compiler, connection, function="NOESIS_FOLD", **extra)
