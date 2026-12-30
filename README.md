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

## From other devices, and from the internet

Inside a Tailscale network, `tailscale serve --bg --https=443 http://127.0.0.1:8000` gives Noesis an HTTPS
address (needed to install it as an app). `tailscale funnel` makes that address public. Before that, in `.env`:

```
NOESIS_BEHIND_PROXY=1          # trust Tailscale's X-Forwarded-Proto / X-Forwarded-For
NOESIS_SECURE_COOKIES=1        # the login cookie only over HTTPS
NOESIS_HSTS_SECONDS=2592000    # browsers use HTTPS only, for 30 days
```

and publish the port only to this computer (`"127.0.0.1:8000:8000"` in `docker-compose.yml`), so everything
goes through HTTPS. Wrong passwords pause logging in (5 per username or 20 per address in 15 minutes), and
search engines are asked not to index anything. Keep passwords long: the login page is then open to anyone.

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
