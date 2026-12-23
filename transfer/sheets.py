"""Spreadsheets: an Excel workbook for reading or sharing, and contacts or inventory from a spreadsheet.

Export writes one sheet per section (tickets also get a "Work log" sheet), headed in the current language.
Import reads .xlsx or .csv; headings may be in Portuguese or English, in any order, and unknown columns
are ignored. A workbook can hold a Contacts sheet and an Inventory sheet at once. Rows go through the
same importer as a backup, so duplicates are skipped the same way.
"""
import csv
import io
import re
import tempfile
from datetime import datetime

from django.utils import timezone, translation
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from contacts.models import Collaborator, Email, Phone
from inventory.models import Equipment
from knowledge.models import Article
from reminders.models import Reminder
from tickets.models import Ticket

from .backup import BackupError, fold

CELL_MAX = 32000  # Excel holds at most 32,767 characters in a cell
LANGUAGES = ("pt", "en")

# Columns that can be read back: (key, heading). Exported in this order.
CONTACT_COLUMNS = [
    ("name", gettext_lazy("Name")), ("role", gettext_lazy("Role / function")),
    ("department", gettext_lazy("Department / service")), ("office", gettext_lazy("Office")),
    ("phone_prefix", gettext_lazy("Phone prefix")), ("phones", gettext_lazy("Phones")), ("emails", gettext_lazy("E-mails")),
    ("notes", gettext_lazy("Notes")), ("archived", gettext_lazy("Archived")),
]
EQUIPMENT_COLUMNS = [
    ("asset_code", gettext_lazy("N.º Património / Inventário")), ("alias", gettext_lazy("Alias")), ("kind", gettext_lazy("Type")),
    ("brand", gettext_lazy("Brand")), ("model", gettext_lazy("Model")), ("serial", gettext_lazy("Serial number")),
    ("operating_system", gettext_lazy("Operating system")), ("location", gettext_lazy("Location / office")),
    ("assigned_to", gettext_lazy("Used by")), ("personal", gettext_lazy("Personal device")), ("status", gettext_lazy("Status")),
    ("notes", gettext_lazy("Notes")), ("archived", gettext_lazy("Archived")),
]
SHEET_NAMES = {
    "contacts": gettext_lazy("Contacts"), "inventory": gettext_lazy("Inventory"), "tickets": gettext_lazy("Tickets"),
    "knowledge": gettext_lazy("Knowledge base"), "reminders": gettext_lazy("Reminders"),
}
IMPORTABLE = ("contacts", "inventory")


def _local(value):
    """Excel has no time zones: datetimes are written as local time."""
    if isinstance(value, datetime) and timezone.is_aware(value):
        return timezone.localtime(value).replace(tzinfo=None)
    return value


def _cell(value):
    if isinstance(value, str):
        return value[:CELL_MAX]
    return _local(value)


def _yes(flag):
    return _("Yes") if flag else ""


def _labelled(items, labels):
    """"4012 (Extensão); 912 345 678 (Telemóvel)" — the first one is the primary."""
    return "; ".join(f"{value} ({labels.get(kind, kind)})" for value, kind in items)


# ---------------------------------------------------------------- export

def _contacts_sheet(user):
    phone_kinds, email_kinds = dict(Phone.KINDS), dict(Email.KINDS)
    rows = []
    for c in Collaborator.objects.prefetch_related("phones", "emails"):
        rows.append([c.name, c.role, c.department, c.office, c.phone_prefix,
                     _labelled([(p.number, p.kind) for p in c.phones.all()], phone_kinds),
                     _labelled([(e.address, e.kind) for e in c.emails.all()], email_kinds),
                     c.notes, _yes(c.archived)])
    return [str(h) for _k, h in CONTACT_COLUMNS], rows


def _inventory_sheet(user):
    rows = []
    for e in Equipment.objects.select_related("assigned_to"):
        rows.append([e.asset_code, e.alias, e.kind_label, e.brand, e.model, e.serial, e.operating_system, e.location,
                     e.assigned_to.name if e.assigned_to else "", _yes(e.personal), e.get_status_display(), e.notes,
                     _yes(e.archived)])
    return [str(h) for _k, h in EQUIPMENT_COLUMNS], rows


def _tickets_sheets(user):
    heads = [_("Code"), _("N.º de Ordem / Ticket"), _("Summary"), _("Opened"), _("Conclusion date"),
             _("Conclusion time"), _("Priority"), _("Technician"), _("Requester"), _("Role / function"),
             _("Department / service"), _("Contact / extension"), _("E-mail"), _("Equipment type"), _("Brand"),
             _("Model"), _("N.º Património / Inventário"), _("Serial number"), _("Operating system"),
             _("Location / office"), _("Type of request"), _("Description of the problem / request"), _("Result"),
             _("Observations / recommendations"), _("Closed"), _("Time spent (minutes)")]
    rows, log_rows = [], []
    tickets = Ticket.objects.select_related("assignee").prefetch_related("log__author").order_by("number")
    for t in tickets:
        entries = sorted(t.log.all(), key=lambda x: (x.created_at, x.pk))
        minutes = sum(e.minutes or 0 for e in entries)
        category = t.category_other if t.category == "other" and t.category_other else t.get_category_display()
        kind = t.eq_kind_other if t.eq_kind == "other" and t.eq_kind_other else t.get_eq_kind_display()
        rows.append([t.code, t.order_number, t.title, t.opened_at, t.end_date, t.end_time,
                     t.get_priority_display(), t.assignee.name if t.assignee else "", t.req_name, t.req_role,
                     t.req_department, t.req_phone, t.req_email, kind, t.eq_brand, t.eq_model, t.eq_asset_code,
                     t.eq_serial, t.eq_os, t.eq_location, category, t.description,
                     t.get_status_display() if t.status else "", t.observations, t.closed_at, minutes or None])
        for e in entries:
            log_rows.append([t.code, e.created_at, e.author.name if e.author else "", e.display_text, e.minutes,
                             _yes(e.is_event)])
    log_heads = [_("Ticket"), _("When"), _("Who"), _("What was done"), _("Minutes"), _("Written by the app")]
    return [(str(SHEET_NAMES["tickets"]), heads, rows), (_("Work log"), log_heads, log_rows)]


def _knowledge_sheet(user):
    heads = [_("Title"), _("Tags"), _("Sources"), _("Article"),
             _("Tickets"), _("Updated"), _("By")]
    rows = []
    for a in Article.objects.select_related("updated_by").prefetch_related("tags", "tickets"):
        rows.append([a.title, ", ".join(t.name for t in a.tags.all()), a.sources, a.body, ", ".join(t.code for t in a.tickets.all()), a.updated_at,
                     a.updated_by.name if a.updated_by else ""])
    return heads, rows


def _reminders_sheet(user):
    heads = [_("Reminder"), _("When"), _("Ticket"), _("Done")]
    rows = [[r.text, r.due_at, r.ticket.code if r.ticket else "", r.done_at]
            for r in Reminder.objects.filter(owner=user).select_related("ticket")] if user else []
    return heads, rows


SHEETS = {"contacts": _contacts_sheet, "inventory": _inventory_sheet, "tickets": _tickets_sheets,
          "knowledge": _knowledge_sheet, "reminders": _reminders_sheet}


def export_workbook(sections, user=None, out=None):
    """An .xlsx with one sheet per chosen section, written to `out` (a temporary file by default), rewound."""
    from .backup import SECTIONS

    wb = Workbook()
    wb.remove(wb.active)
    for section in [s for s in SECTIONS if s in sections]:
        made = SHEETS[section](user)
        for title, heads, rows in (made if isinstance(made, list) else [(str(SHEET_NAMES[section]), *made)]):
            ws = wb.create_sheet(re.sub(r"[\[\]:*?/\\]", "", title)[:31])
            ws.append(heads)
            for row in rows:
                ws.append([_cell(v) for v in row])
                for c in ws[ws.max_row]:
                    if isinstance(c.value, str) and c.value[:1] in "=+-@":
                        c.data_type = "s"  # text, never a formula
            for c in ws[1]:
                c.font = Font(bold=True)
            ws.freeze_panes = "A2"
            if rows:
                ws.auto_filter.ref = ws.dimensions
            for i, head in enumerate(heads, 1):
                values = [len(str(head))] + [len(str(r[i - 1] or "").split("\n")[0]) for r in rows[:200]]
                ws.column_dimensions[get_column_letter(i)].width = min(max(values) + 2, 60)
            for row in ws.iter_rows(min_row=2):
                for c in row:
                    if isinstance(c.value, datetime):
                        c.number_format = "yyyy-mm-dd hh:mm"
                    elif isinstance(c.value, str) and "\n" in c.value:
                        c.alignment = Alignment(wrap_text=True, vertical="top")
    if not wb.sheetnames:
        wb.create_sheet(_("Empty"))
    out = out or tempfile.TemporaryFile()
    wb.save(out)
    out.seek(0)
    return out


# ---------------------------------------------------------------- import

def _names(text_or_choices):
    """Every way a heading or a choice can be written: in each language, folded."""
    out = set()
    for lang in LANGUAGES:
        with translation.override(lang):
            out.add(fold(str(text_or_choices)))
    return out


def _choice(value, choices, default):
    """A choice code from its label in either language (or the code itself)."""
    key = fold(value)
    if not key:
        return default
    for code, label in choices:
        if key == fold(code) or key in _names(label):
            return code
    return None


def _flag(value):
    return fold(value) in {"1", "x", "yes", "sim", "true", "verdadeiro", "s", "y"}


def _split_labelled(value, kinds, default_kind):
    """"4012 (Extensão); 912… (Telemóvel)" -> [{number, kind, primary}], the first one primary."""
    items = []
    for part in re.split(r"[;\n]+", str(value or "")):
        part = part.strip()
        if not part:
            continue
        m = re.match(r"^(.*?)\s*\(([^()]*)\)\s*$", part)
        text, kind = (m.group(1).strip(), _choice(m.group(2), kinds, default_kind) or default_kind) if m else (part, default_kind)
        if text:
            items.append({"value": text, "kind": kind, "primary": not items})
    return items


def _header_map(heads, columns):
    """Column index -> key, for the headings this spreadsheet uses."""
    wanted = {}
    for key, label in columns:
        for name in _names(label) | {fold(key)}:
            wanted[name] = key
    found = {}
    for i, head in enumerate(heads):
        key = wanted.get(fold(head))
        if key and key not in found.values():
            found[i] = key
    return found


def _contact_rows(table):
    heads, *rows = table
    cols = _header_map(heads, CONTACT_COLUMNS)
    out = []
    for n, row in enumerate(rows, 1):
        r = {key: row[i] if i < len(row) else "" for i, key in cols.items()}
        if not str(r.get("name") or "").strip():
            continue
        phones = _split_labelled(r.get("phones"), Phone.KINDS, "extension")
        emails = _split_labelled(r.get("emails"), Email.KINDS, "institutional")
        out.append({
            "id": f"row{n}", "name": str(r["name"]).strip(),
            **{k: str(r.get(k) or "").strip() for k in ("role", "department", "office", "phone_prefix", "notes")},
            "archived": _flag(r.get("archived")),
            "phones": [{"number": p["value"], "kind": p["kind"], "primary": p["primary"]} for p in phones],
            "emails": [{"address": e["value"], "kind": e["kind"], "primary": e["primary"]} for e in emails],
        })
    return out


def _equipment_rows(table):
    heads, *rows = table
    cols = _header_map(heads, EQUIPMENT_COLUMNS)
    kinds = Equipment._meta.get_field("kind").choices
    out = []
    for n, row in enumerate(rows, 1):
        r = {key: str(row[i] if i < len(row) and row[i] is not None else "").strip() for i, key in cols.items()}
        if not any(r.get(k) for k in ("asset_code", "brand", "model", "serial", "kind")):
            continue
        kind = _choice(r.get("kind"), kinds, "other")
        out.append({
            "id": f"row{n}", **{k: r.get(k, "") for k in ("asset_code", "alias", "brand", "model", "serial",
                                                             "operating_system", "location", "notes")},
            "kind": kind or "other", "kind_other": "" if kind else r.get("kind", ""),
            "status": _choice(r.get("status"), Equipment.STATUSES, "in_use") or "in_use",
            "archived": _flag(r.get("archived")), "personal": _flag(r.get("personal")),
            "assigned_to": {"name": r["assigned_to"]} if r.get("assigned_to") else None,
        })
    return out


def _guess_section(title, heads):
    """Which section a sheet holds: by its name, else by its headings."""
    name = fold(re.sub(r"\.(csv|xlsx)$", "", str(title), flags=re.I))
    for section in IMPORTABLE:
        if name in _names(SHEET_NAMES[section]):
            return section
    if len(_header_map(heads, EQUIPMENT_COLUMNS)) >= 3 and any(
            fold(h) in _names(EQUIPMENT_COLUMNS[0][1]) | _names(gettext_lazy("Serial number")) for h in heads):
        return "inventory"
    if any(fold(h) in _names(gettext_lazy("Name")) for h in heads):
        return "contacts"
    return None


def _tables_from_xlsx(fileobj):
    try:
        wb = load_workbook(fileobj, read_only=True, data_only=True)
    except Exception:  # openpyxl raises many kinds for a damaged file
        raise BackupError(_("This spreadsheet can't be read. Save it as .xlsx or .csv and try again.")) from None
    tables = []
    for ws in wb.worksheets:
        rows = [["" if v is None else v for v in row] for row in ws.iter_rows(values_only=True)]
        rows = [r for r in rows if any(str(v).strip() for v in r)]
        if rows:
            tables.append((ws.title, rows))
    wb.close()
    return tables


def _tables_from_csv(fileobj, name):
    raw = fileobj.read()
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=";,\t")
    except csv.Error:
        dialect = csv.excel
    rows = [r for r in csv.reader(io.StringIO(text), dialect) if any(v.strip() for v in r)]
    return [(name, rows)] if rows else []


def read_spreadsheet(fileobj, name):
    """Records found in a spreadsheet, as {section: rows}. Raises BackupError if there are none."""
    tables = _tables_from_csv(fileobj, name) if name.lower().endswith(".csv") else _tables_from_xlsx(fileobj)
    data = {}
    for title, table in tables:
        section = _guess_section(title, table[0])
        if section and section not in data:
            data[section] = (_contact_rows if section == "contacts" else _equipment_rows)(table)
    if not data:
        raise BackupError(_("No contacts or equipment found in this spreadsheet. The first row must hold the "
                            "column names, such as “Name” or “N.º Património / Inventário”."))
    return data
