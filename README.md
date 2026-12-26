<p align="center"><img src="static/img/favicon.svg" width="112" alt="Noesis logo"></p>

<h1 align="center">Noesis</h1>

<p align="center">A self-hosted help desk for an IT office, in Portuguese and English.</p>

Support tickets that follow the paper *Ficha de Assistência Técnica*, with a work log per ticket, an equipment inventory, contacts, a knowledge base and reminders. A ticket stays open until it's solved or closed, and stays flagged until the signed paper form is attached.

**Version 0.1.0.** [CHANGELOG.md](CHANGELOG.md) · [SPEC.md](SPEC.md)

## Run it with Docker

```powershell
copy .env.example .env
docker compose up -d
```

Open http://localhost:8000 and create the first account. Everything is in the `noesis-data` volume. To reach it from other PCs, add the server's name or IP to `NOESIS_ALLOWED_HOSTS` in `.env`.

Backups: profile menu → **Export and import** (.zip to restore, .xlsx to read), or `python manage.py noesis_export` / `noesis_import` for scheduled ones.

## Development (Windows)

Needs Python 3.13 and Node.js.

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
npm install; npm run build
$env:NOESIS_DEBUG = "1"; $env:NOESIS_DATA_DIR = ".devdata"
.venv\Scripts\python manage.py migrate
.venv\Scripts\python manage.py seed_demo   # fictional data
.venv\Scripts\python manage.py runserver
```

Tests: `manage.py test`. Translations: `python tools/messages.py extract`, edit `locale/pt/LC_MESSAGES/django.po`, then `compile`.

## Licence

GPL-2.0.
