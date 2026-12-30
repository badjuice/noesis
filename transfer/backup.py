"""Export and import Noesis data as a ZIP backup.

The ZIP holds manifest.json, one JSON file per section (contacts.json, inventory.json, tickets.json,
knowledge.json, reminders.json) and the attached files under files/. Any set of sections can be exported
and imported on its own.

Importing adds what is new and leaves alone what is already there ("skip duplicates"):
  contacts  same name (case and accents ignored)
  inventory same N.º Património or serial number; without either, same type, brand, model, location and user
  tickets   same number (T-0003)
  knowledge same title (case and accents ignored)
  reminders yours, with the same text and time
References between records (a ticket's requester and device, a device's user, an article's tickets) are
kept: first through the backup's own ids, then by those same keys against what is already in Noesis.
People (technicians, authors) are matched by username; someone not found is left blank.
Attached files come along only when a new record uses them, and links to them inside the text are
rewritten to the new copies.
"""
import hashlib
import json
import re
import tempfile
import unicodedata
import zipfile

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime, parse_time
from django.utils.translation import gettext as _

from common.markdown import ATTACHMENT_URL, attachment_ids
from common.models import Attachment, FileGroup, FileTag
from contacts.models import Collaborator, Email, Phone
from inventory.models import Equipment, EquipmentLink, normalize_code
from knowledge.models import Article, Revision, Tag
from reminders.models import Reminder
from tickets.models import CATEGORIES, Ticket, TicketLink, WorkLogEntry

FORMAT = 1
SECTIONS = ["contacts", "inventory", "tickets", "knowledge", "reminders"]  # also the import order
MAX_UNPACKED = 8 * 1024 ** 3  # refuse a ZIP that would unpack to more than this
TICKET_FIELDS = [
    "order_number", "title", "priority", "req_name", "req_role", "req_department", "req_phone", "req_email",
    "eq_kind", "eq_kind_other", "eq_brand", "eq_model", "eq_asset_code", "eq_serial", "eq_os", "eq_location", "eq_personal",
    "category", "category_other", "description", "status", "observations",
]
EQUIPMENT_FIELDS = ["asset_code", "alias", "kind", "kind_other", "brand", "model", "serial", "operating_system",
                    "location", "personal", "status", "notes", "archived"]
CONTACT_FIELDS = ["name", "role", "department", "office", "phone_prefix", "notes", "archived"]


class BackupError(Exception):
    """The file can't be imported; the message says why, for the person importing it."""


def fold(text):
    """Lowercase, without accents and extra spaces: "  Ação " and "acao" are the same."""
    text = unicodedata.normalize("NFKD", " ".join(str(text or "").split()).casefold())
    return "".join(c for c in text if not unicodedata.combining(c))


def _iso(value):
    return value.isoformat() if value else None


def _tag(tag):
    return {"name": tag.name, "hue": tag.hue} if tag else None


def _username(user):
    return user.username if user else None


def contact_ref(c):
    return {"id": c.pk, "name": c.name} if c else None


def equipment_ref(e):
    return {"id": e.pk, "asset_code": e.asset_code, "serial": e.serial} if e else None


# ---------------------------------------------------------------- export

def _export_contacts(user):
    rows, files = [], set()
    for c in Collaborator.objects.prefetch_related("phones", "emails").order_by("pk"):
        rows.append({
            "id": c.pk, **{f: getattr(c, f) for f in CONTACT_FIELDS},
            "created_at": _iso(c.created_at), "updated_at": _iso(c.updated_at),
            "phones": [{"kind": p.kind, "number": p.number, "primary": p.primary} for p in c.phones.all()],
            "emails": [{"kind": e.kind, "address": e.address, "primary": e.primary} for e in c.emails.all()],
        })
        files |= attachment_ids(c.notes)
    return rows, files


def _export_inventory(user):
    rows, files = [], set()
    for e in Equipment.objects.select_related("assigned_to").prefetch_related("links", "attachments").order_by("pk"):
        rows.append({
            "id": e.pk, **{f: getattr(e, f) for f in EQUIPMENT_FIELDS},
            "assigned_to": contact_ref(e.assigned_to),
            "created_at": _iso(e.created_at), "updated_at": _iso(e.updated_at),
            "links": [{"label": link.label, "url": link.url} for link in e.links.all()],
        })
        files |= attachment_ids(e.notes) | {a.pk for a in e.attachments.all()}
    return rows, files


def _export_tickets(user):
    rows, files = [], set()
    tickets = (Ticket.objects.select_related("assignee", "closed_by", "created_by", "requester", "equipment")
               .prefetch_related("log__author", "links_out__to_ticket", "starred_by", "attachments", "helpers").order_by("number"))
    for t in tickets:
        log = []
        for entry in sorted(t.log.all(), key=lambda x: (x.created_at, x.pk)):
            log.append({"author": _username(entry.author), "created_at": _iso(entry.created_at), "text": entry.text,
                        "minutes": entry.minutes, "is_event": entry.is_event, "event": entry.event, "event_data": entry.event_data, "edited_at": _iso(entry.edited_at),
                        "history": entry.history})
            files |= attachment_ids(entry.text, *(h.get("text", "") for h in entry.history or []))
        rows.append({
            "number": t.number, **{f: getattr(t, f) for f in TICKET_FIELDS},
            "opened_at": _iso(t.opened_at), "end_date": _iso(t.end_date),
            "end_time": _iso(t.end_time),
            "closed_at": _iso(t.closed_at), "created_at": _iso(t.created_at), "updated_at": _iso(t.updated_at),
            "assignee": _username(t.assignee), "closed_by": _username(t.closed_by), "created_by": _username(t.created_by),
            "starred_by": [u.username for u in t.starred_by.all()],
            "requester": contact_ref(t.requester), "equipment": equipment_ref(t.equipment),
            "helpers": [contact_ref(c) for c in t.helpers.all()],
            "log": log,
            "links": [{"to": link.to_ticket.number, "kind": link.kind, "created_at": _iso(link.created_at)}
                      for link in t.links_out.all()],
        })
        files |= attachment_ids(t.description, t.observations) | {a.pk for a in t.attachments.all()}
    return rows, files


def _export_knowledge(user):
    rows, files = [], set()
    articles = (Article.objects.select_related("created_by", "updated_by")
                .prefetch_related("tags", "tickets", "revisions__edited_by", "attachments").order_by("pk"))
    for a in articles:
        revisions = sorted(a.revisions.all(), key=lambda r: (r.edited_at, r.pk))
        rows.append({
            "id": a.pk, "title": a.title, "body": a.body, "sources": a.sources, "tags": [t.name for t in a.tags.all()],
            "tickets": sorted(t.number for t in a.tickets.all()),
            "created_by": _username(a.created_by), "created_at": _iso(a.created_at),
            "updated_by": _username(a.updated_by), "updated_at": _iso(a.updated_at),
            "revisions": [{"title": r.title, "body": r.body, "sources": r.sources, "edited_by": _username(r.edited_by),
                           "edited_at": _iso(r.edited_at)} for r in revisions],
        })
        files |= attachment_ids(a.body, *(r.body for r in revisions)) | {x.pk for x in a.attachments.all()}
    return rows, files


def _export_reminders(user):
    """Only the reminders of the person exporting: reminders are private."""
    rows, files = [], set()
    if user is None:
        return rows, files
    for r in Reminder.objects.filter(owner=user).select_related("ticket").order_by("pk"):
        rows.append({"text": r.text, "due_at": _iso(r.due_at), "done_at": _iso(r.done_at),
                     "created_at": _iso(r.created_at), "ticket": r.ticket.number if r.ticket else None})
        files |= attachment_ids(r.text)
    return rows, files


EXPORTERS = {"contacts": _export_contacts, "inventory": _export_inventory, "tickets": _export_tickets,
             "knowledge": _export_knowledge, "reminders": _export_reminders}


def export_backup(sections, user=None, out=None):
    """Write a backup of the given sections to `out` (a binary file; a temporary file by default) and return it,
    rewound. Reminders are those of `user`."""
    sections = [s for s in SECTIONS if s in sections]
    out = out or tempfile.TemporaryFile()
    counts, files = {}, set()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for section in sections:
            rows, used = EXPORTERS[section](user)
            counts[section] = len(rows)
            files |= used
            zf.writestr(f"{section}.json", json.dumps(rows, ensure_ascii=False, indent=1))
        attachments = []
        for att in Attachment.objects.filter(pk__in=files).select_related("ticket", "equipment", "article", "uploaded_by",
                                                                          "tag", "group__tag"):
            if not att.file:
                continue
            try:
                with att.file.open("rb") as fh:
                    data = fh.read()
            except OSError:
                continue  # the file is gone from disk; the text keeps its (broken) link
            path = f"files/{att.pk}/{re.sub(r'[^A-Za-z0-9._ -]', '_', att.original_name)[:120] or 'file'}"
            zf.writestr(zipfile.ZipInfo(path, date_time=timezone.localtime(att.uploaded_at).timetuple()[:6]), data,
                        compress_type=zipfile.ZIP_STORED if att.is_image else zipfile.ZIP_DEFLATED)
            attachments.append({
                "id": att.pk, "path": path, "name": att.original_name, "content_type": att.content_type,
                "sha256": att.sha256, "is_image": att.is_image, "kind": att.kind,
                "uploaded_at": _iso(att.uploaded_at), "uploaded_by": _username(att.uploaded_by),
                "ticket": att.ticket.number if att.ticket else None,
                "equipment": att.equipment_id, "article": att.article_id,
                "tag": _tag(att.tag), "group": att.group_id, "position": att.position,
                "group_tag": _tag(att.group.tag) if att.group else None,
                "group_order": att.group.order if att.group else None,
                "group_name": att.group.name if att.group else "",
                "display_name": att.display_name, "description": att.description, "order": att.order,
            })
        zf.writestr("attachments.json", json.dumps(attachments, ensure_ascii=False, indent=1))
        zf.writestr("manifest.json", json.dumps({
            "app": "noesis", "format": FORMAT, "version": settings.VERSION,
            "exported_at": timezone.now().isoformat(), "exported_by": _username(user),
            "sections": sections, "counts": counts, "files": len(attachments),
        }, ensure_ascii=False, indent=1))
    out.seek(0)
    return out


# ---------------------------------------------------------------- import

def read_backup(fileobj):
    """Open a backup and check it is one this version can read. Returns (zipfile, manifest)."""
    try:
        zf = zipfile.ZipFile(fileobj)
    except (zipfile.BadZipFile, OSError):
        raise BackupError(_("This isn't a ZIP file.")) from None
    if sum(i.file_size for i in zf.infolist()) > MAX_UNPACKED:
        raise BackupError(_("This ZIP is too large to import."))
    try:
        manifest = json.loads(zf.read("manifest.json"))
    except (KeyError, ValueError):
        raise BackupError(_("This ZIP isn't a Noesis backup (manifest.json is missing).")) from None
    if not isinstance(manifest, dict) or manifest.get("app") != "noesis":
        raise BackupError(_("This ZIP isn't a Noesis backup."))
    if not isinstance(manifest.get("format"), int) or manifest["format"] > FORMAT:
        raise BackupError(_("This backup was made by a newer version of Noesis. Update Noesis first."))
    manifest["sections"] = [s for s in SECTIONS if s in (manifest.get("sections") or [])]
    return zf, manifest


def _rows(zf, name):
    try:
        rows = json.loads(zf.read(name))
    except KeyError:
        return []
    except ValueError:
        raise BackupError(_("%(name)s in this backup is damaged.") % {"name": name}) from None
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise BackupError(_("%(name)s in this backup is damaged.") % {"name": name})
    return rows


def _dt(value):
    if not value:
        return None
    dt = parse_datetime(str(value))
    if dt and timezone.is_naive(dt):
        dt = timezone.make_aware(dt)
    return dt


def _text(value, limit=None):
    value = "" if value is None else str(value)
    return value[:limit] if limit else value


class Report:
    """What an import did (or would do): per section, how many were added and which were already there."""

    def __init__(self):
        self.sections = {}
        self.files = 0
        self.unknown_people = set()

    def section(self, name):
        return self.sections.setdefault(name, {"added": 0, "skipped": []})

    def added(self, name):
        self.section(name)["added"] += 1

    def skipped(self, name, label):
        self.section(name)["skipped"].append(label)

    @property
    def total_added(self):
        return sum(s["added"] for s in self.sections.values())


class Importer:
    def __init__(self, user, files_zip=None, attachments=(), dry_run=False):
        self.user = user
        self.zip = files_zip
        self.dry_run = dry_run
        self.report = Report()
        self.attachments = {a.get("id"): a for a in attachments if isinstance(a, dict)}
        self.new_files = {}            # backup attachment id -> new Attachment (or None in a dry run)
        self.groups = {}               # backup file group id -> new FileGroup
        self.contacts = {}             # backup id -> Collaborator
        self.devices = {}              # backup id -> Equipment
        self.new_tickets = {}          # number -> Ticket created by this import
        self.new_articles = {}         # backup id -> Article created by this import
        self.users = {u.username: u for u in get_user_model().objects.all()}
        self.contact_names = {}
        for c in Collaborator.objects.order_by("pk"):
            self.contact_names.setdefault(fold(c.name), c)

    # -- people and references
    def person(self, username):
        if not username:
            return None
        found = self.users.get(username)
        if found is None:
            self.report.unknown_people.add(username)
        return found

    def contact(self, ref):
        if not isinstance(ref, dict):
            return None
        return self.contacts.get(ref.get("id")) or self.contact_names.get(fold(ref.get("name")))

    def device(self, ref):
        if not isinstance(ref, dict):
            return None
        if ref.get("id") in self.devices:
            return self.devices[ref["id"]]
        for field in ("asset_code", "serial"):
            code = normalize_code(ref.get(field) or "")
            if code:
                found = Equipment.objects.filter(**{field: code}).first()
                if found:
                    return found
        return None

    # -- attached files
    def file(self, old_id):
        """The new attachment id for a file of the backup, copying it in on first use. None if it isn't there."""
        if old_id in self.new_files:
            att = self.new_files[old_id]
            return att.pk if att else old_id
        meta = self.attachments.get(old_id)
        if not meta or self.zip is None:
            return None
        try:
            data = self.zip.read(meta["path"])
        except (KeyError, zipfile.BadZipFile):
            return None
        self.report.files += 1
        if self.dry_run:
            self.new_files[old_id] = None
            return old_id
        name = _text(meta.get("name"), 255) or "file"
        att = Attachment(original_name=name, content_type=_text(meta.get("content_type"), 100) or "application/octet-stream",
                         size=len(data), sha256=_text(meta.get("sha256"), 64), is_image=bool(meta.get("is_image")),
                         kind=meta.get("kind") if meta.get("kind") in dict(Attachment.KINDS) else "file",
                         uploaded_by=self.person(meta.get("uploaded_by")))
        att.sha256 = hashlib.sha256(data).hexdigest()
        same = Attachment.objects.filter(sha256=att.sha256).exclude(file="").first()
        if same:
            att.file.name = same.file.name
        else:
            att.file.save(name, ContentFile(data), save=False)
        att.save()
        if meta.get("uploaded_at"):
            Attachment.objects.filter(pk=att.pk).update(uploaded_at=_dt(meta["uploaded_at"]))
        self.new_files[old_id] = att
        return att.pk

    def text(self, value):
        """Text from the backup, with its links to attached files pointing at the imported copies."""
        value = _text(value)

        def swap(m):
            new = self.file(int(m.group(1)))
            return f"/files/a/{new}/" if new else m.group(0)

        return ATTACHMENT_URL.sub(swap, value)

    def own_files(self):
        """Files that belonged to a record this import created come along with it."""
        for old_id, meta in self.attachments.items():
            owner = {}
            if meta.get("ticket") in self.new_tickets:
                owner["ticket"] = self.new_tickets[meta["ticket"]]
            elif meta.get("article") in self.new_articles:
                owner["article"] = self.new_articles[meta["article"]]
            elif meta.get("equipment") in self.devices and self.devices[meta["equipment"]].pk in self.created_devices:
                owner["equipment"] = self.devices[meta["equipment"]]
            if not owner:
                continue
            self.file(old_id)
            att = self.new_files.get(old_id)
            if att is not None:
                for field, obj in owner.items():
                    setattr(att, field, obj)
                # Its tag, and the group it was attached with (tickets only), come along too.
                # Its tag, name given, description and place, and the group it was attached with (tickets only).
                small = lambda v: v if isinstance(v, int) and -10**6 < v < 10**6 else 0
                att.tag = self.tag(meta.get("tag"))
                att.display_name = str(meta.get("display_name") or "")[:255]
                att.description = str(meta.get("description") or "")[:2000]
                att.order = small(meta.get("order"))
                old_group = meta.get("group")
                if old_group and "ticket" in owner:
                    if old_group not in self.groups:
                        self.groups[old_group] = FileGroup.objects.create(ticket=owner["ticket"], tag=self.tag(meta.get("group_tag")),
                                                                          order=small(meta.get("group_order")),
                                                                          name=str(meta.get("group_name") or "")[:120])
                    att.group = self.groups[old_group]
                    att.position = meta.get("position") if isinstance(meta.get("position"), int) and 0 <= meta["position"] < 32000 else 0
                att.save(update_fields=[*owner, "tag", "group", "position", "display_name", "description", "order"])

    def tag(self, meta):
        """A file tag from the backup: the one of the same name here, or a new one in the backup's colour."""
        if not isinstance(meta, dict):
            return None
        hue = meta.get("hue")
        return FileTag.named(_text(meta.get("name"), 40), hue if isinstance(hue, int) else None)

    # -- sections
    def contacts_section(self, rows):
        for r in rows:
            name = _text(r.get("name"), 150).strip()
            if not name:
                continue
            existing = self.contact_names.get(fold(name))
            if existing:
                self.contacts[r.get("id")] = existing
                self.report.skipped("contacts", name)
                continue
            c = Collaborator.objects.create(
                name=name, role=_text(r.get("role"), 120), department=_text(r.get("department"), 150),
                office=_text(r.get("office"), 120), phone_prefix="".join(c for c in _text(r.get("phone_prefix"), 6) if c.isdigit()),
                notes=self.text(r.get("notes")), archived=bool(r.get("archived")))
            for p in r.get("phones") or []:
                if isinstance(p, dict) and p.get("number"):
                    Phone.objects.create(collaborator=c, number=_text(p["number"], 40), primary=bool(p.get("primary")),
                                         kind=p.get("kind") if p.get("kind") in dict(Phone.KINDS) else "other")
            for e in r.get("emails") or []:
                if isinstance(e, dict) and e.get("address"):
                    Email.objects.create(collaborator=c, address=_text(e["address"], 254), primary=bool(e.get("primary")),
                                         kind=e.get("kind") if e.get("kind") in dict(Email.KINDS) else "other")
            self._dates(Collaborator, c, r)
            self.contacts[r.get("id")] = c
            self.contact_names[fold(name)] = c
            self.report.added("contacts")

    def inventory_section(self, rows):
        self.created_devices = getattr(self, "created_devices", set())
        for r in rows:
            kind = r.get("kind") if r.get("kind") in dict(Equipment._meta.get_field("kind").choices) else "other"
            values = {f: _text(r.get(f), Equipment._meta.get_field(f).max_length) for f in EQUIPMENT_FIELDS
                      if f not in ("kind", "archived", "notes", "status", "personal")}
            values.update(kind=kind, archived=bool(r.get("archived")), personal=bool(r.get("personal")),
                          status=r.get("status") if r.get("status") in dict(Equipment.STATUSES) else "in_use")
            if kind == "other" and r.get("kind") and r.get("kind") != "other" and not values["kind_other"]:
                values["kind_other"] = _text(r.get("kind"), 60)
            user = self.contact(r.get("assigned_to"))
            existing = self._same_device(values, user)
            label = " ".join(p for p in (values["brand"], values["model"]) if p) or values["asset_code"] or kind
            if existing:
                self.devices[r.get("id")] = existing
                self.report.skipped("inventory", f"{label} ({values['asset_code']})" if values["asset_code"] else label)
                continue
            e = Equipment.objects.create(**values, assigned_to=user, notes=self.text(r.get("notes")))
            for link in r.get("links") or []:
                if isinstance(link, dict) and link.get("url"):
                    EquipmentLink.objects.create(equipment=e, label=_text(link.get("label"), 120) or "Link",
                                                 url=_text(link["url"], 500))
            self._dates(Equipment, e, r)
            self.devices[r.get("id")] = e
            self.created_devices.add(e.pk)
            self.report.added("inventory")

    def _same_device(self, values, user):
        asset, serial = normalize_code(values["asset_code"]), normalize_code(values["serial"])
        if asset or serial:
            q = Equipment.objects.none()
            if asset:
                q = q | Equipment.objects.filter(asset_code=asset)
            if serial:
                q = q | Equipment.objects.filter(serial=serial)
            return q.first()
        key = tuple(fold(values[f]) for f in ("kind", "kind_other", "brand", "model", "location")) + (user.pk if user else None,)
        for e in Equipment.objects.filter(asset_code="", serial=""):
            if tuple(fold(getattr(e, f)) for f in ("kind", "kind_other", "brand", "model", "location")) + (e.assigned_to_id,) == key:
                return e
        return None

    def tickets_section(self, rows):
        existing = set(Ticket.objects.values_list("number", flat=True))
        statuses = dict(Ticket._meta.get_field("status").choices)
        for r in rows:
            try:
                number = int(r.get("number"))
            except (TypeError, ValueError):
                continue
            if number <= 0:
                continue
            title = _text(r.get("title"), 200) or f"T-{number:04d}"
            if number in existing:
                self.report.skipped("tickets", f"T-{number:04d} · {title}")
                continue
            values = {f: _text(r.get(f), Ticket._meta.get_field(f).max_length) for f in TICKET_FIELDS
                      if f not in ("description", "observations", "eq_personal")}
            values["eq_personal"] = bool(r.get("eq_personal"))
            values["title"] = title
            values["req_name"] = values["req_name"] or "—"
            if values["priority"] not in dict(Ticket._meta.get_field("priority").choices):
                values["priority"] = "normal"
            if values["category"] not in dict(Ticket._meta.get_field("category").choices):
                values["category"] = "other"
            if values["status"] not in statuses:
                values["status"] = ""
            if values["eq_kind"] not in dict(Ticket._meta.get_field("eq_kind").choices):
                values["eq_kind"] = ""
            t = Ticket.objects.create(
                number=number, **values,
                description=self.text(r.get("description")), observations=self.text(r.get("observations")),
                opened_at=_dt(r.get("opened_at")) or timezone.now(),
                # Backups from before 0.3 call the conclusion date "intervention_date".
                end_date=parse_date(r.get("end_date") or r.get("intervention_date") or "") if (
                    r.get("end_date") or r.get("intervention_date")) else None,
                end_time=parse_time(r["end_time"]) if r.get("end_time") else None,
                closed_at=_dt(r.get("closed_at")),
                assignee=self.person(r.get("assignee")), closed_by=self.person(r.get("closed_by")),
                created_by=self.person(r.get("created_by")),
                requester=self.contact(r.get("requester")), equipment=self.device(r.get("equipment")),
            )
            helpers = [self.contact(ref) for ref in r.get("helpers") or []]
            t.helpers.set([c for c in helpers if c])
            starred = [self.person(u) for u in r.get("starred_by") or []]
            t.starred_by.set([u for u in starred if u])
            for entry in r.get("log") or []:
                if not isinstance(entry, dict):
                    continue
                history = [dict(h, text=self.text(h.get("text"))) for h in entry.get("history") or [] if isinstance(h, dict)]
                minutes = entry.get("minutes")
                WorkLogEntry.objects.create(
                    ticket=t, author=self.person(entry.get("author")), created_at=_dt(entry.get("created_at")) or t.opened_at,
                    text=self.text(entry.get("text")), minutes=minutes if isinstance(minutes, int) and minutes >= 0 else None,
                    is_event=bool(entry.get("is_event")), event=_text(entry.get("event"), 20),
                    event_data=entry.get("event_data") if isinstance(entry.get("event_data"), dict) else {}, edited_at=_dt(entry.get("edited_at")), history=history)
            self._dates(Ticket, t, r)
            self.new_tickets[number] = t
            existing.add(number)
            self.report.added("tickets")
        # Links once every ticket of the backup is in, so a link to a later ticket isn't lost.
        for r in rows:
            t = self.new_tickets.get(r.get("number"))
            for link in (r.get("links") or []) if t else []:
                to = Ticket.objects.filter(number=link.get("to")).first() if isinstance(link, dict) else None
                if to and to != t:
                    kind = link.get("kind") if link.get("kind") in dict(TicketLink.KINDS) else "related"
                    TicketLink.objects.get_or_create(from_ticket=t, to_ticket=to, defaults={"kind": kind})

    def knowledge_section(self, rows):
        titles = {fold(a.title) for a in Article.objects.only("title")}
        categories = dict(CATEGORIES)
        for r in rows:
            title = _text(r.get("title"), 200).strip()
            if not title:
                continue
            if fold(title) in titles:
                self.report.skipped("knowledge", title)
                continue
            created_at = _dt(r.get("created_at")) or timezone.now()
            a = Article.objects.create(
                title=title, body=self.text(r.get("body")),
                sources=_text(r.get("sources")),
                created_by=self.person(r.get("created_by")), created_at=created_at,
                updated_by=self.person(r.get("updated_by")), updated_at=_dt(r.get("updated_at")) or created_at)
            names = [name for name in (r.get("tags") or []) if isinstance(name, str) and name.strip()]
            # Backups from before 0.3 had a type of request and equipment models: they become tags.
            if r.get("category") in categories and r.get("category") != "other":
                names.append(str(categories[r["category"]]))
            names += _text(r.get("applies_to"), 300).split(",")
            tags = {}
            for name in names:
                if name.strip():
                    tag = Tag.get(name)
                    tags.setdefault(tag.pk, tag)
            a.tags.set(list(tags.values())[:10])
            a.tickets.set(Ticket.objects.filter(number__in=[n for n in r.get("tickets") or [] if isinstance(n, int)]))
            for rev in r.get("revisions") or []:
                if isinstance(rev, dict):
                    Revision.objects.create(article=a, title=_text(rev.get("title"), 200) or title,
                                            body=self.text(rev.get("body")), sources=_text(rev.get("sources")),
                                            edited_by=self.person(rev.get("edited_by")),
                                            edited_at=_dt(rev.get("edited_at")) or a.updated_at)
            if not a.revisions.exists():
                a.snapshot(a.updated_by)
            self.new_articles[r.get("id")] = a
            titles.add(fold(title))
            self.report.added("knowledge")

    def reminders_section(self, rows):
        mine = {(fold(r.text), r.due_at) for r in Reminder.objects.filter(owner=self.user)}
        for r in rows:
            due = _dt(r.get("due_at"))
            text = _text(r.get("text"))
            ticket = Ticket.objects.filter(number=r.get("ticket")).first() if r.get("ticket") else None
            if not due or not (text.strip() or ticket):
                continue
            if (fold(text), due) in mine:
                self.report.skipped("reminders", text.strip()[:60] or f"T-{ticket.number:04d}")
                continue
            Reminder.objects.create(owner=self.user, text=self.text(text), due_at=due, ticket=ticket,
                                    done_at=_dt(r.get("done_at")), created_at=_dt(r.get("created_at")) or timezone.now())
            mine.add((fold(text), due))
            self.report.added("reminders")

    def _dates(self, model, obj, row):
        """Keep the original created/updated times (auto fields can't be set on create)."""
        dates = {f: _dt(row.get(f)) for f in ("created_at", "updated_at") if row.get(f)}
        if dates:
            model.objects.filter(pk=obj.pk).update(**dates)

    def run(self, data):
        """`data` maps section name -> list of records."""
        self.created_devices = set()
        for section in SECTIONS:
            if section in data:
                if section == "reminders" and self.user is None:
                    continue
                getattr(self, f"{section}_section")(data[section])
                self.report.section(section)
        self.own_files()
        return self.report


def import_records(data, user, dry_run=False, files_zip=None, attachments=()):
    """Import sections given as records (from a backup or a spreadsheet). All or nothing."""
    with transaction.atomic():
        report = Importer(user, files_zip, attachments, dry_run).run(data)
        if dry_run:
            transaction.set_rollback(True)
    return report


def import_backup(fileobj, user, sections=None, dry_run=False):
    """Import a ZIP backup (all of its sections, or only `sections`). With dry_run, nothing is saved:
    the report says what would happen."""
    zf, manifest = read_backup(fileobj)
    chosen = [s for s in manifest["sections"] if sections is None or s in sections]
    data = {s: _rows(zf, f"{s}.json") for s in chosen}
    return import_records(data, user, dry_run, zf, _rows(zf, "attachments.json")), manifest
