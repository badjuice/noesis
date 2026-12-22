# Noesis — help desk specification (draft)

Spec version: 0.12.0 (2026-12-18). Name: **Noesis** (Greek for pure intellect or understanding; fits an app that remembers every intervention).

A self-hosted help desk for an IT/service desk team: support tickets with signed sign-off, an equipment inventory, a contacts list and a knowledge base. It starts as a one-person tool and grows into a small-team tool.

## 1. Guiding principles

1. **Portable and self-hostable.** It runs with `docker compose up` as one app container plus a data volume. No cloud services are required.
2. **Archive first.** The first job is to record support interventions completely and keep them unchanged once closed.
3. **Simple UI.** A top bar, a left sidebar and a content area. No clutter.
4. **Grow without rewrites.** The data model includes multi-user and roles from day one, even while there's only one user.
5. **Technicians only.** Only technicians use the app. Requesters never log in; the app records who asked, what the problem was and what was done to solve it.
6. **Bilingual.** Portuguese and English from v0.1, switchable per user.

## 2. Release phases

| Phase | Scope |
|---|---|
| **v0.1 — Archive (MVP)** | Login (single admin user), tickets with the support form, sign-off and status, collaborators (contacts), equipment inventory, Markdown fields with attachments, ticket links, filters, Docker deployment |
| **v0.2 — Knowledge** | Knowledge base, `#T-0001` mentions everywhere, starred tickets, reminders, dashboard cards |
| **v0.3 — Team** | Multiple technicians, roles, take/reassign tickets, in-app notifications, activity log |
| **v0.4 — Time** | Work calendar (hours, weekends, holidays, days off), business-time ticket age, clock-in/clock-out time tracking |
| **v0.5 — Reports** | Statistics, reports for the last month, 3 months or year, or all time, PDF export |
| **Later** | Kanban board, prioritisation, more statuses, import of legacy forms (see §5a) |
| **Someday / maybe** | Requester self-service: requesters submit their own requests. Wanted eventually, no date. |

## 3. Data model

### Ticket
- **Code**: `T-0001`, `T-0002`, … sequential, never reused. After `T-9999` it grows to `T-10000`. The number **is the form's N.º Ficha** (Ficha 1 = `T-0001`).
- **N.º de Ordem / Ticket**: optional free-text field, kept because it's on the paper form (its purpose is unknown).
- Title, description (Markdown), solution / work notes (Markdown)
- Requester → Collaborator
- Equipment → zero or more Equipment items
- Assigned technician → Technician (nullable = unassigned)
- Status (see §4), priority (later)
- Opened at, resolved at, closed at
- Related tickets (see §5)
- Attachments
- Sign-off: technician signature + requester signature, signed at
- Watchers / starred-by (per user)

### Support form — *Ficha de Assistência Técnica*

The ticket mirrors the current paper form section by section, so the printed PDF looks like what people already know.

| § | Paper section | Fields |
|---|---|---|
| Header | Gabinete de Informática — Ficha de Assistência Técnica | **N.º Ficha** |
| 1 | Identificação da Solicitação | Data de Abertura, Data da Intervenção, Hora de Início, Hora de Conclusão, **Prioridade** (Baixa / Normal / Alta / Crítica), N.º de Ordem / Ticket |
| 2 | Identificação do Solicitante | Nome do Utilizador, Departamento / Serviço, Cargo / Função, Contacto / Extensão, E-mail → *taken from the Collaborator record* |
| 3 | Identificação do Equipamento | Tipo (Desktop, Portátil, Impressora, Scanner, Monitor, Rede, Outro + text), Marca, Modelo, N.º Património / Inventário, N.º de Série, Localização / Gabinete → *taken from the Equipment record* |
| 4 | Motivo da Solicitação | Tipo (Avaria, Software, Rede/Internet, Impressão, E-mail, Sistema/Aplicação, Instalação/Configuração, Manutenção, Segurança, Acesso, Outro), Descrição do problema / solicitação |
| 5 | Resultado da Intervenção | Estado (see §4), Observações / recomendações |
| 6 | Confirmação e Assinaturas | Utilizador / Solicitante (nome, assinatura, data); Técnico Responsável (nome, assinatura, data); **Responsável pelo Gabinete de Informática** (nome, assinatura, data) |
| Footer | Termo de encerramento | Fixed text: the signature confirms the record of the intervention and the service status at closing. |

Notes:
- Picking a Collaborator and an Equipment item fills §2 and §3 automatically. A one-off requester or device can still be typed in by hand.
- The paper form has no field for *what was done*. The work log (§4a) fills that gap and is printed on the form.
- **Priority** is on the paper form, so it moves from "later" to v0.1 (as a field; sorting and planning by priority come later).

### Equipment (inventory)
- **N.º Património / Inventário** (the institution's in-house asset code), type (desktop, laptop, printer, scanner, monitor, network, phone, other), brand, model, serial number
- **Alias** (optional): the name people know the device by ("Computador de Reuniões"). Shown instead of brand and model where set, which then show beside it; search and the help desk's device filter find it
- **Operating system**: shown and stored **only for desktops and laptops**, hidden for every other type
- Not tracked for now: IP/MAC address, purchase date, warranty end
- Location: office / room, and the collaborator who uses it, both optional
- Status (in use, in stock, in repair, retired)
- **Links**: a list of `label + URL` (documentation, drivers, manuals)
- Notes (Markdown), attachments
- History: every ticket involving this equipment

### Technician (user)
- Name, email, profile picture, password (hashed)
- Role (see §6), preferences, saved signature

### Collaborator (contact)
- Name (required). Everything else is optional: role, department, office, notes.
- **Phone numbers**: any number of them, each with a type: *extension*, *institutional*, *mobile*, *personal*, *other*. Optional.
- **E-mails**: any number of them, each with a type: *institutional*, *personal*, *other*. Optional.
- One phone and one e-mail can be marked **primary**. The primary ones go on the printed form; if none is marked, the institutional one is used.
- History: their tickets and equipment
- Personal data: store only what's needed; visible only to logged-in users.

### Editing contacts and equipment (v0.1)
- **Contacts** and **Inventory** each get a list page (search + filters), a detail page and an edit form. Records can be created, edited and archived (archived records are hidden from pickers but keep their history).
- **Reuse when filling a form:** the ticket form has a search-as-you-type picker for the requester and for the equipment. Choosing one fills §2 / §3 instantly, so a returning requester's details are never typed twice.
- **Create on the fly:** if the person or device isn't in the list yet, type the details straight into the ticket form. The record is created when the ticket is saved (see the two checkboxes below).
- **"Save to contacts" option (ticket form, §2 Requester):** works like "Track in inventory" below. Ticked by default: a hand-typed requester becomes a contact (the phone as primary extension, the e-mail as primary institutional). Untick it for a one-off requester. Hidden when a saved contact was picked.
- **No retyping:** a typed name that matches one saved contact links that contact, unless the typed details differ or several people share the name; then the form asks. Picking a device fills in its user when no requester was entered. Department, role, brand, model, operating system and location suggest values used before. **Reuse text** inserts earlier work log steps or observations.
- **"Track in inventory" option (ticket form, §3 Equipment):** when the equipment is typed in by hand instead of picked from the inventory, a checkbox **Track in inventory** appears under the equipment fields.
  - Ticked (default): saving the ticket creates an Equipment record from the typed fields (type, brand, model, N.º Património, serial, location, OS for desktops/laptops) and links the ticket to it, so the device's history starts with this ticket.
  - Unticked: the details are stored on the ticket only. Untick it for one-off or personal devices.
  - Duplicate check: if the typed N.º Património or serial number already exists in the inventory, the form says so and offers to link the existing record instead of creating a second one. The check ignores case and extra spaces: N.º Património and serial numbers are stored trimmed and in capitals, so "cms-0087 " and "CMS-0087" are the same label.
  - Equipment picked from the inventory is already tracked, so the checkbox is hidden.
- **Picking equipment can suggest the requester and vice versa:** choosing a collaborator lists the equipment assigned to them first.
- **Closed tickets keep what was true at the time.** When a ticket closes, the requester and equipment details shown on it are frozen, so editing a contact later (new phone, new department) never changes an archived form. Open tickets always show the current details. A correction (a misspelt name, a wrong model) can reach closed tickets too when the edit form's **Also correct the closed tickets** box is ticked.
- **Location on a ticket** is where the work was done, which isn't always where the device or the person usually is. It is filled from the linked device only when empty, and stays editable while a device is linked.
- **Personal devices:** an Equipment record can be marked as personal (it belongs to the person who uses it, not the institution). The ticket keeps a copy of the flag like its other equipment details.
- **Phone numbers** are shown as `(+238) 991 23 45`. A direct line made of the office prefix and an extension (`333 4099`) is saved as the extension (`4099`). The country code and the direct-line pattern are settings (`NOESIS_PHONE_COUNTRY_CODE`, `NOESIS_PHONE_DIRECT_LINE`).

### Knowledge base article
- Title, body (Markdown), tags
- **Sources**: optional list of `label + URL` (or free-text citation), one per line
- Linked tickets and tags (a tag can be anything: printer, network, LaserJet M404). No type of request or equipment model fields: tags do that job. Articles can be referred to from any Markdown text through the # button, as a link
- Created/updated by and at; edit history (every saved version, which can be brought back)
- **Turn into article:** any ticket, open or closed, can start an article. It brings the title, the type of request and equipment model as tags, the problem, the work log steps (numbered, without the lines the app writes) and the observations, and links the ticket. The technician removes what only applied to that ticket.
- The ticket page lists linked articles and suggests up to three that **might help**: articles with tags found in the ticket (summary, description, equipment, type of request; case and accents ignored) first, then articles whose title shares two or more words with the summary. Linking an article to a closed ticket is allowed: the link is kept on the article, so the archived record doesn't change.

### Supporting entities
- **Attachment**: file on disk + metadata (owner record, filename, type, size, hash)
- **TimeEntry**: technician, ticket, start, end (v0.4)
- **CalendarDay**: date, type (holiday / day off / vacation), optional technician (v0.4)
- **Reminder**: owner, due at, text (Markdown, can mention `#T-0001`), optional ticket (then the text may be empty), done at. Private to its owner. Snooze moves it to tomorrow at the same time.
- **ActivityEvent**: who, what, when, which record (v0.3)
- **Notification**: recipient, event, read/unread (v0.3)

## 4. Ticket lifecycle

A ticket's state comes from the form's **"Result of the intervention"** section: a result status plus an **Observations / recommendations** text field (Markdown).

| Result status | Ticket is |
|---|---|
| *(none yet)* | Open |
| Pendente — Pending | Open |
| Encaminhado para reparação — Sent to repair | Open |
| A aguardar peça/material — Awaiting part / material | Open |
| Parcialmente resolvido — Partially solved | Open (unfinished) |
| **Resolvido — Solved** | **Closed**, final |
| **Não resolvido — Unsolved** | **Closed**, final |
| **Substituição necessária — Replacement necessary** | **Closed**, final (can't be fixed in-house, or a third party is responsible, e.g. large printers) |

- The four non-final statuses keep the ticket open (unfinished) until someone updates it and are easy to find with the "By result" filter. When something changes (parts arrive, a repair comes back, the device turns out to be beyond repair), the technician updates the status and adds a work log entry (§4a).
- Choosing a final status closes the ticket. Closing flow: fill in the form in the app → print it or save a PDF → requester and technician sign the paper → **scan or photo of the signed form is attached** → ticket becomes **read-only** (archive). Paper forms stay in use; the app is the digital record alongside them.
- The head of IT signature (*Responsável pelo Gabinete*) exists only on paper. The app prints the field but never requires it.
- Any later work on a closed ticket goes in a new ticket linked to it (§5), the way Jira links issues.
- Closed tickets never reopen (§5).

## 4a. Work log (per ticket) — v0.1

Each ticket has a **work log**: a running list of what the technician did, one entry per step.

> 09:05 · Installed Windows 11
> 09:40 · Installed 10 programs: Microsoft Office, 7-Zip, ImageGlass, Blender, AIMP…
> 10:10 · Status → Awaiting part / material (needs new SSD)

- An entry has: time, technician, text (Markdown), optional attachments, optional time spent.
- A status change automatically adds an entry, so the history shows *when* and *why* the status moved.
- Entries can be edited until the ticket closes (edits are kept in history). After closing they are read-only.
- The ticket page shows one **timeline**: work log entries plus automatic events (assigned, linked, signed).
- The work log is printed on the form's PDF, between §4 and §5.
- The work log is separate from the app-wide **activity feed** (§10).

## 5. Related tickets instead of reopening

Closed tickets are never reopened. They are signed archive records.

- **"New related ticket"** on any ticket creates a new code (e.g. `T-0042`) that links to the old one and copies its requester, equipment and description. You then edit only what changed.
- Link types: *follow-up of*, *related to*, *duplicate of*.
- Writing `#T-0001` in any Markdown field creates a clickable link (showing the ticket's summary on hover; a code with no ticket stays plain text), and the mentioned ticket lists "mentioned in": other tickets, articles, contact and device notes, and the user's own reminders.
- Every Markdown field has a formatting toolbar (heading, bold, italic, strikethrough, lists, checklist, quote, code, horizontal line, link, mention, attach) and the shortcuts Ctrl+B / I / K, Ctrl+Shift+X and Ctrl+Enter to save (more below).
- Shortcuts in text, in both views: Ctrl+E code, Ctrl+Shift+1/2/3 headings, Ctrl+Shift+8/7/9 lists, Ctrl+Shift+. quote, Ctrl+. switches the view. Around the app: `/` or Ctrl+K search, N new ticket, G then a letter to go to a page, ? lists every shortcut. Alt is never used, since AltGr types characters on Portuguese keyboards. Buttons show their label and shortcut on hover.
- Two views of the same text: **Texto simples** (the Markdown itself) and **Markdown** (a live preview you type into: what you write is drawn as it will look, and the line with the cursor shows its marks so they can be changed; checklist boxes can be clicked).
- Supported: three heading sizes, horizontal lines (`---`, `***`), `~~strikethrough~~`, tables, and fenced code blocks with a language (```` ```python ````), coloured and with a Copy button. Links to tickets and articles show as badges. Pictures show as thumbnails that open whole on a click.
- Attachments in text are limited to `NOESIS_UPLOAD_MAX_MB` (10 MB by default) each; a larger file is refused before it is sent.

## 5a. Legacy forms

Older forms were recorded less thoroughly than new ones. They will be imported later (the user will provide them) under a **separate code series** so they never mix with `T-` tickets. Prefix: `L-0001` (legacy). Mentions like `#L-0001` work the same way.

- Imported legacy records are read-only archives, and fields that are missing in the old forms stay empty.
- A new ticket can link to a legacy record, as in §5.
- The import format (scans, Word, Excel, paper) will be decided once the files are available.

## 6. Users and roles

- Users are technicians only. Requesters exist as Collaborator records and have no login.
- **v0.1**: one admin user with every permission.
- **v0.3**:
  - **Admin**: manages users, inventory and settings, and does everything else.
  - **Lead technician**: manages tickets and inventory, and can reassign anyone's tickets.
  - **Technician**: works on their own tickets and on unassigned ones, and has read-only access elsewhere.
- Any technician can **take** an unassigned ticket. The current assignee (or a lead/admin) can **reassign** it.

## 7. Markdown fields and attachments

- One editor component for every large text field.
- Two views, both editable: **Plain text** (the Markdown with its marks) and **Markdown** (rendered, typed into directly; it writes Markdown back). The last view chosen is remembered.
- Pasting rich text (e.g. from a web page or Word) is converted to Markdown.
- **Paste images from the clipboard** or drag-and-drop files. Each file is uploaded and inserted as a link or image.
- Size limit per file is configurable (default 10 MB).
- **Storage**: files on disk in the Docker data volume, with only metadata in the database. Screenshots are converted to WebP on upload, with the original kept optionally. Identical files are stored once (by hash).

## 8. Time

- **Work calendar**: working hours (default Mon–Fri, 08:00–16:00, configurable), weekends, holidays, and per-person days off/vacation.
- **Ticket age is counted in business time only.** Nothing has to be paused by hand: a ticket open from Friday 15:00 to Monday 09:00 counts 2 hours, not 66. This replaces the idea of an automatic Friday 16:00 pause.
- **Clock-in / clock-out** on a ticket records the time a technician actually worked on it. One running clock per technician; it stops automatically at the end of the working day.
- Two metrics per ticket: **time open (business hours)** and **time worked (logged)**.

## 9. Ticket filters

A filter bar on every ticket list:

| Filter | Shows |
|---|---|
| All | every ticket (no filter) |
| Mine | assigned to the logged-in user |
| Assigned | assigned to anyone |
| Unassigned | nobody assigned |
| Starred | starred by the logged-in user |
| Open | no final result yet (any non-final result status) |
| Closed | final result (Solved, Unsolved or Replacement necessary) |
| Needs signed form | closed, but the signed paper form hasn't been attached yet |
| By result | any single result status, e.g. "Awaiting part / material", or "No result yet" |

Plus search, and filters by requester, equipment, technician and date range.

## 10. Activity log and notifications (v0.3)

- **Activity feed**: one automatic line per event across the app ("Opened T-0042", "Closed T-0040 as Solved", "Added equipment …", "Edited KB article …"). Toggle between *Me* and *Team*. Shows the latest events by default, with "Show all" paginating through the full history.
- It is **separate from the ticket work log** (§4a). Individual work log entries don't appear in the feed; at most it says "Added 3 log entries to T-0042".
- **In-app notifications**: ticket assigned to you, mentioned, reassigned, a reminder is due. A bell in the top bar with an unread count.

## 11. Reports (v0.5)

- Periods: last month, last 3 months, last year, all time (and a custom range).
- Content: tickets opened/closed, outcomes, average business-time resolution per technician, time worked, top equipment/models with issues, top requesters/departments.
- Shown as charts in the app; **exported to PDF**.

## 12. Preferences

- **Profile**: name, email, picture, password
- **Appearance**: color theme (Cape Verde flag / Município do Sal logo) and light / dark / system mode
- **Notifications**: which events notify you
- **Accessibility**: font size, reduced motion, high contrast
- **Language & region**: UI language (Português / English), date/time format, time zone
- **Signature**: draw or upload your signature, applied when you sign off a ticket

## 13. UI layout

```
┌──────────────────────────────────────────────────────┐
│ Top bar: search (everything) · new ticket            │
├──────────────┬───────────────────────────────────────┤
│ Dashboard    │                                       │
│ Overview     │   Content                             │
│ Help desk    │   (Dashboard: stat cards, shortcut    │
│ Knowledge    │    cards, reminders, my open tickets) │
│ Reminders    │                                       │
│ Contacts     │                                       │
│ Inventory    │                                       │
│              │                                       │
│ v0.1.0       │                                       │
│ [pic] Name   │                                       │
│       email  │                                       │
└──────────────┴───────────────────────────────────────┘
```

**Dashboard cards**: average resolution time, my open tickets, unassigned count, awaiting parts, reminders due, and links to stats.

## 13a. Themes

Both themes ship with the app and are **switchable** at any time, each with light and dark variants:
- A quick Flag / Logo switch and a dark-mode toggle sit in the top bar.
- The choice is saved per user (Preferences → Appearance) once login exists; until then it is saved in the browser.
- The default theme for new users is set by the admin.

| Theme | Blue | Red | Yellow | Other |
|---|---|---|---|---|
| **Cape Verde flag** | `#003893` | `#CF2027` | `#F7D116` | white |
| **Município do Sal logo** | `#069CD7` (sky), `#0679B8` (deep) | `#E0342D` | `#FAC41A` | green `#0D9046` for details |

How the colors are used, and every other visual rule, is in [DESIGN.md](DESIGN.md). Most of the interface is neutral; the theme sets the blue.

Only the colors are used. The municipal emblem itself is not part of the app.

## 14. Technical stack (decided: Django + HTMX)

Chosen on 2026-12-16 after comparing two proofs of concept with the same screens (`poc-django/` and `poc-react/`). The Django version is the starting point for the real build.

- **Backend**: Python + Django. It has built-in auth, groups/permissions (for roles later), migrations and an admin panel, and suits a forms-and-records app well.
- **Frontend**: server-rendered pages + HTMX for interactivity, Tailwind for styling (compiled at build time, not from a CDN), and small JS pieces where needed (Markdown editor, signature pad, styled confirm dialogs). No separate SPA to build or deploy.
- **Database**: SQLite by default (one file, trivial backups). PostgreSQL is supported via an environment variable for team use.
- **PDF**: v0.1 prints the form from the browser (print or "Save as PDF"), laid out for A4 and always in Portuguese like the official form. WeasyPrint (HTML → PDF) comes with the reports in v0.5.
- **Language**: each technician picks Portuguese or English in Preferences. Until they do, the server default applies (`NOESIS_LANGUAGE`, Portuguese); the browser's language is ignored, so a PC set up in English still shows Portuguese.
- **Deployment**: one Docker image, a `docker-compose.yml`, and one volume for `/data` (database + uploads). Backup = copy the volume.
- **License**: GPL-2.0, published on GitHub as badjuice (per your usual setup), unless you want it private.

## 15. Open questions

None right now.

Answered (2026-12-16): stack is Django + HTMX; both color themes are kept and switchable; technicians only, no requester login; UI in Portuguese and English; only technicians create tickets, requester self-service is "someday"; legacy forms are imported later under their own code series.

## Changelog

- **0.12.0 — 2026-12-18**: the top-bar search covers tickets, articles, contacts and equipment, as a dropdown while typing and a results page on Enter; an exact ticket code opens the ticket. Checklist boxes in saved text can be ticked.
- **0.11.0 — 2026-12-18**: v0.2 as built: reminders (private, optional ticket, snooze), "mentioned in" sources, the Markdown toolbar, and a Reminders item in the sidebar with the due count.
- **0.10.0 — 2026-12-18**: the knowledge base as built: sources one per line, an optional type of request, edit history with restore, "Turn into article" from any ticket, and suggested articles on the ticket page.
- **0.9.0 — 2026-12-17**: written down what v0.1 does where the build settled details. Requesters typed by hand get a "Save to contacts" checkbox (ticked by default), mirroring "Track in inventory", instead of a "＋ New" pop-up. New "Needs signed form" filter. N.º Património and serial numbers are compared without regard to case or spaces. Printing uses the browser's print / save as PDF for now. The language defaults to the server setting, not the browser. Closed filter now names all three final results.

- **0.8.1 — 2026-12-16**: "Track in inventory" is ticked by default.
- **0.8.0 — 2026-12-16**: added a "Track in inventory" checkbox under the ticket form's equipment section. It turns hand-typed equipment into an inventory record, with a duplicate check on N.º Património and serial number.
- **0.7.0 — 2026-12-16**: contacts and equipment are editable in v0.1 (list, detail, edit, archive). Ticket form gets search pickers that fill §2/§3 from saved records, with "＋ New" to create one on the fly. Collaborators can have any number of phone numbers and e-mails, each typed (institutional, personal, …) and all optional, with a primary one for the printed form. Closed tickets freeze the requester and equipment details.
- **0.6.0 — 2026-12-16**: stack decided: Django + HTMX. Both color themes are kept and switchable (top bar + Preferences → Appearance, saved per user). Tailwind is compiled at build time in the real app.
- **0.5.0 — 2026-12-16**: name is Noesis. Replacement necessary is final. The T number is the form's N.º Ficha; N.º de Ordem is an optional free-text field. The head of IT signature is paper-only. Closing flow and L prefix confirmed. Equipment gets an operating-system field for desktops and laptops only; IP/MAC and dates left out. Ticket work log and activity feed are separate. Added the two color themes (§13a) and the two proofs of concept (§14).
- **0.4.1 — 2026-12-16**: Partially solved is now an open (unfinished) status. Replacement necessary is still marked final, pending confirmation.
- **0.4.0 — 2026-12-16**: mapped the paper form (*Ficha de Assistência Técnica*) field by field. Pending, Sent to repair and Awaiting part/material are non-final; Solved, Partially solved, Unsolved and Replacement necessary close the ticket. Added the per-ticket work log (§4a) in v0.1. Priority moves into v0.1 as a field. Added the third signature (head of IT) and a proposed scan-and-attach closing step.
- **0.3.1 — 2026-12-16**: set the dev name to Codex.
- **0.3.0 — 2026-12-16**: replaced the lifecycle with the form's result statuses (Solved and Unsolved are final and close the ticket). Dropped the separate "Resolved" filter in favour of Open / Closed / By result. Confirmed that closed tickets never reopen.
- **0.2.0 — 2026-12-16**: recorded the answers to the first questions. Added principles: technicians only, Portuguese + English. Added a legacy-forms section (§5a) with a separate `L-` code series, and requester self-service as "someday / maybe". The requester-signature question is reworded.
- **0.1.0 — 2026-12-16**: first draft from the voice-call notes.
