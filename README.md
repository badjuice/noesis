# Noesis

A self-hosted help desk for an IT office: support tickets that follow the paper *Ficha de Assistência Técnica*, a work log per ticket, an equipment inventory and a contacts list. In Portuguese and English.

**Version 0.1.0.** See [CHANGELOG.md](CHANGELOG.md) for what's in it and [SPEC.md](SPEC.md) for the full plan.

## Run it with Docker

```powershell
copy .env.example .env
docker compose up -d
```

Open http://localhost:8000 and create the first account. Everything Noesis stores (database, uploaded files, secret key) is in the `noesis-data` volume, so backing up that volume backs up everything.

To reach it from other PCs, add the server's name or IP address to `NOESIS_ALLOWED_HOSTS` in `.env`. Every setting is explained in [.env.example](.env.example).

## Export, import and backups

In the app: profile menu → **Export and import**. Choose what to export (contacts, inventory, tickets, knowledge base, your reminders, or all of them):

- **Backup (.zip)**: everything, attached files included, and can be imported back. Importing shows what the file adds before saving anything, and only adds new records: ones already there (same ticket number, contact name, article title, N.º Património or serial number) are left as they are.
- **Spreadsheet (.xlsx)**: for reading or sharing. Contacts and inventory can also be imported from a spreadsheet (.xlsx or .csv) with the same column names, in Portuguese or English.

From the command line, for scheduled backups:

```sh
docker compose exec noesis python manage.py noesis_export --user <your username> --out /data/backup.zip
docker compose exec noesis python manage.py noesis_import /data/backup.zip --user <your username> --dry-run
```

## Run it for development (Windows)

Needs Python 3.13 and Node.js.

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
npm install
npm run build
$env:NOESIS_DEBUG = "1"; $env:NOESIS_DATA_DIR = ".devdata"
.venv\Scripts\python manage.py migrate
.venv\Scripts\python manage.py seed_demo
.venv\Scripts\python manage.py runserver
```

`seed_demo` adds fictional demo data; the login is in [tickets/management/commands/seed_demo.py](tickets/management/commands/seed_demo.py). Use `npm run watch` while editing templates so the CSS keeps up.

- Tests: `.venv\Scripts\python manage.py test`
- Translations: edit `locale/pt/LC_MESSAGES/django.po`, then `python tools/messages.py compile`. After adding new text to the app, run `python tools/messages.py extract` first.

## How a ticket goes

1. **New ticket.** Pick the requester and the equipment from your contacts and inventory, or type them in. Typed ones are saved as new records unless you untick the box.
2. **Work log.** Note what you did as you go, with the time spent. Paste screenshots straight in.
3. **Result.** Pending, Sent to repair, Awaiting part and Partially solved keep it open. Solved, Unsolved and Replacement necessary close it for good. Later work goes in a new related ticket.
4. **Paper.** Print the form, sign it with the requester, and attach the scan or photo. Until you do, the ticket shows under **Needs signed form**.

## Licence

GPL-2.0.
