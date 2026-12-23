"""How a list is shown: as a table ("list") or as cards. Remembered per list in the session."""

VIEWS = ("list", "cards")


def chosen_view(request, name):
    """The view asked for in ?view=, remembered for next time; else the one last chosen; else the table."""
    key = f"view_{name}"
    view = request.GET.get("view")
    if view in VIEWS:
        request.session[key] = view
        return view
    return request.session.get(key, "list")
