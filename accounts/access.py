"""What an account with honorary or view-only access may do (User.access).

View only ("viewer"): sees everything, and only its own account changes: preferences, password, sessions and
its starred tickets. No reminders either (they are added). Honorary, below, may also add.

It sees everything and adds new things: tickets, contacts, devices, articles, work log entries, files and links.
It changes, archives, removes and deletes nothing that already exists, and doesn't import, delete all, or take or
restore a complete copy (which holds everyone's password hashes). Its own account stays its own: preferences,
password, sessions, its private reminders and its starred tickets.

Checked on every request by HonoraryAccessMiddleware, by the name of the address: anything not listed here is
refused, so an action added to the app later is closed to honorary access until it is added here on purpose.
"""
from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _

# May be sent (POST): adding something new, or about the account itself.
MAY_SEND = {
    "ticket_new", "ticket_add_log", "ticket_upload", "ticket_add_link", "ticket_link_article", "ticket_star",
    "ticket_reuse", "ticket_mention",
    "contact_new", "equipment_new", "article_new",
    "upload", "markdown_preview",  # pasting a picture into the editor; showing what Markdown will look like
    "reminder_list", "reminder_edit", "reminder_done", "reminder_snooze", "reminder_delete",  # only its own
    "preferences", "set_appearance", "password_change", "logout_others", "logout", "login",
    "search", "data_export",
}
# May not even be opened: the pages for changing something.
MAY_NOT_OPEN = {
    "ticket_edit", "ticket_edit_log", "ticket_edit_files", "contact_edit", "equipment_edit", "article_edit",
    "article_restore", "data_import", "data_import_confirm",
}


# View only: its own account, nothing else.
VIEWER_MAY_SEND = {"ticket_star", "ticket_reuse", "ticket_mention", "markdown_preview",
                   "preferences", "set_appearance", "password_change", "logout_others", "logout", "login",
                   "search", "data_export"}
VIEWER_MAY_NOT_OPEN = MAY_NOT_OPEN | {"ticket_new", "contact_new", "equipment_new", "article_new", "reminder_edit"}


def allowed(name, method, access="honorary"):
    viewer = access == "viewer"
    if method in ("GET", "HEAD", "OPTIONS"):
        return name not in (VIEWER_MAY_NOT_OPEN if viewer else MAY_NOT_OPEN)
    return name in (VIEWER_MAY_SEND if viewer else MAY_SEND)


class HonoraryAccessMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view, args, kwargs):
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated or user.can_change:
            return None
        match = request.resolver_match
        if allowed(match.url_name if match else None, request.method, user.access):
            return None
        text = (_("Your access lets you see, not add, change or delete.") if user.access == "viewer"
                else _("Your access lets you see and add, not change or delete."))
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
