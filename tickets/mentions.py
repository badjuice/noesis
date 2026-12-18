"""Where a ticket is mentioned (#T-0001) in other records' Markdown (SPEC §5: the ticket lists "mentioned in")."""
from common.markdown import MENTION


def _mentions(text, number):
    return any(int(n) == number for n in MENTION.findall(text or ""))


def mentioned_in(ticket, user):
    """Places that mention this ticket, newest first: other tickets (description, observations, work log),
    articles, contacts, devices and the user's own reminders. One entry per place."""
    from contacts.models import Collaborator
    from inventory.models import Equipment
    from knowledge.models import Article
    from reminders.models import Reminder

    from .models import Ticket, WorkLogEntry

    n = ticket.number
    # A first cut in the database ("#T-" and the number without its zeros), then the exact check.
    pattern = r"#T-0*%d(?![0-9])" % n
    found = {}

    def add(key, when, **item):
        if key not in found or found[key]["when"] < when:
            found[key] = dict(item, when=when)

    for t in Ticket.objects.exclude(pk=ticket.pk).filter(description__regex=pattern) | \
            Ticket.objects.exclude(pk=ticket.pk).filter(observations__regex=pattern):
        where = [w for w, text in (("description", t.description), ("observations", t.observations)) if _mentions(text, n)]
        if where:
            add(("t", t.pk), t.updated_at, kind="ticket", obj=t, where=where[0])
    for e in WorkLogEntry.objects.exclude(ticket=ticket).filter(text__regex=pattern, is_event=False).select_related("ticket"):
        if _mentions(e.text, n):
            add(("t", e.ticket_id), e.created_at, kind="ticket", obj=e.ticket, where="log")
    for a in Article.objects.filter(body__regex=pattern):
        if _mentions(a.body, n):
            add(("a", a.pk), a.updated_at, kind="article", obj=a)
    for c in Collaborator.objects.filter(notes__regex=pattern):
        if _mentions(c.notes, n):
            add(("c", c.pk), c.updated_at, kind="contact", obj=c)
    for d in Equipment.objects.filter(notes__regex=pattern):
        if _mentions(d.notes, n):
            add(("e", d.pk), d.updated_at, kind="equipment", obj=d)
    for r in Reminder.objects.filter(owner=user, text__regex=pattern).exclude(ticket=ticket):
        if _mentions(r.text, n):
            add(("r", r.pk), r.created_at, kind="reminder", obj=r)
    return sorted(found.values(), key=lambda i: i["when"], reverse=True)
