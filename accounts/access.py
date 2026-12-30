"""What an account may do, by its permission switches (User.may_add, may_change, may_delete). Seeing is
logging in at all (is_active); superusers may always do everything.

Each address needs some of "add", "change" and "delete", by its name. Sending (POST) to an address that is not
listed needs "change", so an action added to the app later is closed to limited accounts until it is listed here
on purpose. Its own account is always its own: preferences, password, sessions, its starred tickets.

Checked on every request by HonoraryAccessMiddleware.
"""
from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _

# Its own account, and reading: no permission needed.
ALWAYS = {
    "ticket_star", "ticket_reuse", "ticket_mention", "markdown_preview",
    "preferences", "set_appearance", "password_change", "logout_others", "logout", "login",
    "search", "data_export",
}
# Sending these adds something new.
ADDS = {
    "ticket_new", "ticket_add_log", "ticket_upload", "ticket_add_link", "ticket_link_article",
    "contact_new", "equipment_new", "article_new",
    "upload",  # pasting a picture into the editor
    "reminder_list", "reminder_edit", "reminder_done", "reminder_snooze", "reminder_delete",  # only its own
}
# Sending these deletes, removes or archives something that exists.
DELETES = {
    "ticket_remove_link", "ticket_unlink_article", "ticket_delete_file", "article_delete",
    "contact_archive", "equipment_archive", "data_clear",
}
# Replaces everything: needs all three.
EVERYTHING = {"snapshot_restore"}
# Pages that are only for changing, or only for adding: not even opened without it.
OPEN_TO_CHANGE = {
    "ticket_edit", "ticket_edit_log", "ticket_edit_files", "contact_edit", "equipment_edit", "article_edit",
    "article_restore", "data_import", "data_import_confirm", "snapshot_download",
}
OPEN_TO_ADD = {"ticket_new", "contact_new", "equipment_new", "article_new", "reminder_edit"}


def needs(name, method):
    """The permissions an address needs: a set of "add", "change", "delete"."""
    if method in ("GET", "HEAD", "OPTIONS"):
        return {"change"} if name in OPEN_TO_CHANGE else {"add"} if name in OPEN_TO_ADD else set()
    if name in ALWAYS:
        return set()
    if name in ADDS:
        return {"add"}
    if name in DELETES:
        return {"delete"}
    if name in EVERYTHING:
        return {"add", "change", "delete"}
    return {"change"}


def missing(user, name, method):
    has = {"add": user.can_add, "change": user.can_change, "delete": user.can_delete}
    return [p for p in ("add", "change", "delete") if p in needs(name, method) and not has[p]]


class HonoraryAccessMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view, args, kwargs):
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated or user.has_all:
            return None
        match = request.resolver_match
        lacking = missing(user, match.url_name if match else None, request.method)
        if not lacking:
            return None
        text = {"add": _("Your account may not add new things."),
                "change": _("Your account may not change what exists."),
                "delete": _("Your account may not delete or archive.")}[lacking[0]]
        back = request.headers.get("Referer") or ""
        if not url_has_allowed_host_and_scheme(back, {request.get_host()}, request.is_secure()):
            back = "/"
        if request.headers.get("HX-Request"):
            # Inside the page (a status, a reorder…): reload it, with the message on top.
            messages.error(request, text)
            response = HttpResponse(status=403)
            response["HX-Redirect"] = back
            return response
        messages.error(request, text)
        return redirect(back)
