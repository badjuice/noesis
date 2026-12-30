"""A complete copy of Noesis: the whole database (accounts and preferences too) and every stored file, to move
to another computer, or to go back to later. Restoring one replaces everything that is there now.

Unlike the backup (transfer/backup.py), which carries records to merge into another Noesis and never accounts,
this is the app as it was: log in there with the same accounts and carry on.

The .zip holds:
    noesis-snapshot.json   kind, the app's version, when, and the database migrations it has
    noesis.sqlite3         the database, copied safely while the app runs (SQLite's backup)
    files/…                attached files and profile pictures (not previews/: they are made again)

It contains password hashes (not the passwords, but they can be guessed at): keep it like a key.

Restoring sets what is there aside first, in DATA_DIR/restore-old-<when>/ (the database and the files), so a
restore can be undone by hand. A copy from a newer Noesis (with migrations this one doesn't know) is refused;
an older one is brought up to date (migrate). SQLite only.
"""
import json
import os
import shutil
import sqlite3
import tempfile
import zipfile
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.db import connections
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.recorder import MigrationRecorder
from django.utils import timezone
from django.utils.translation import gettext as _

KIND = "noesis-snapshot"
MANIFEST = "noesis-snapshot.json"
DB_NAME = "noesis.sqlite3"
SKIP = {"previews"}  # under MEDIA_ROOT: made again from the files when needed


class SnapshotError(Exception):
    pass


def available():
    return settings.DATABASES["default"]["ENGINE"].endswith("sqlite3")


def _db_path():
    return Path(settings.DATABASES["default"]["NAME"])


def _media():
    return Path(settings.MEDIA_ROOT)


def _applied():
    return sorted(f"{app}.{name}" for app, name in MigrationRecorder(connections["default"]).applied_migrations())


def make(out_dir=None):
    """Write the complete copy to a temporary file and return its path (the caller sends and removes it)."""
    if not available():
        raise SnapshotError(_("A complete copy needs the SQLite database."))
    work = Path(tempfile.mkdtemp(prefix="noesis-snapshot-", dir=out_dir or settings.DATA_DIR))
    db_copy = work / DB_NAME
    src = sqlite3.connect(_db_path())
    dst = sqlite3.connect(db_copy)
    with dst:
        src.backup(dst)  # a consistent copy, even while the app is writing
    dst.close()
    src.close()
    target = work / "snapshot.zip"
    manifest = {"kind": KIND, "version": settings.VERSION, "created": timezone.now().isoformat(),
                "migrations": _applied()}
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
        zf.writestr(MANIFEST, json.dumps(manifest, indent=2))
        zf.write(db_copy, DB_NAME)
        media = _media()
        if media.is_dir():
            for path in sorted(media.rglob("*")):
                rel = path.relative_to(media)
                if path.is_file() and rel.parts[0] not in SKIP and not path.name.endswith(".part"):
                    # Pictures and PDFs are already compressed: stored as they are, which is much faster.
                    kind = zipfile.ZIP_STORED if path.suffix.lower() in {".webp", ".jpg", ".jpeg", ".png", ".pdf", ".zip", ".docx", ".xlsx", ".pptx"} else zipfile.ZIP_DEFLATED
                    zf.write(path, f"files/{rel.as_posix()}", compress_type=kind)
    db_copy.unlink()
    return target


def inspect(path):
    """What a complete copy holds, checked: its manifest, plus counts from its database. Raises SnapshotError."""
    try:
        zf = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        raise SnapshotError(_("This isn't a complete copy of Noesis (not a .zip file)."))
    with zf:
        names = set(zf.namelist())
        if MANIFEST not in names or DB_NAME not in names:
            raise SnapshotError(_("This isn't a complete copy of Noesis. (An export from “Export” is imported with “Import”.)"))
        try:
            manifest = json.loads(zf.read(MANIFEST))
        except ValueError:
            raise SnapshotError(_("The copy's description can't be read."))
        if manifest.get("kind") != KIND:
            raise SnapshotError(_("This isn't a complete copy of Noesis."))
        for name in names:  # nothing may land outside the files folder
            if name.startswith("/") or ".." in Path(name).parts:
                raise SnapshotError(_("The copy holds a file with an unsafe name."))
        known = {f"{app}.{name}" for app, name in MigrationLoader(None, ignore_no_migrations=True).disk_migrations}
        newer = [m for m in manifest.get("migrations", []) if m not in known]
        if newer:
            raise SnapshotError(_("This copy comes from a newer Noesis (%(version)s). Update this one first, then restore it.")
                                % {"version": manifest.get("version", "?")})
        with tempfile.TemporaryDirectory(dir=settings.DATA_DIR) as tmp:
            db = Path(tmp) / DB_NAME
            with zf.open(DB_NAME) as fh, open(db, "wb") as out:
                shutil.copyfileobj(fh, out)
            counts = _counts(db)
        files = sum(1 for n in names if n.startswith("files/") and not n.endswith("/"))
    return {**manifest, "counts": counts, "files": files}


def _counts(db):
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise SnapshotError(_("The copy's database is damaged."))
            count = lambda table: con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "accounts_user" not in tables:
                raise SnapshotError(_("The copy's database has no accounts."))
            wanted = {"users": "accounts_user", "tickets": "tickets_ticket", "contacts": "contacts_collaborator",
                      "equipment": "inventory_equipment", "articles": "knowledge_article", "files": "common_attachment"}
            users = [r[0] for r in con.execute("SELECT username FROM accounts_user ORDER BY username")]
            return {**{k: count(t) for k, t in wanted.items() if t in tables}, "usernames": users}
        finally:
            con.close()
    except sqlite3.DatabaseError:
        raise SnapshotError(_("The copy's database can't be read."))


def restore(path):
    """Replace the database and the files with the copy's. What was there goes to DATA_DIR/restore-old-<when>/.
    Returns that folder. Everyone is logged out (the copy has its own sessions); log in with its accounts."""
    info = inspect(path)
    data = Path(settings.DATA_DIR)
    aside = data / f"restore-old-{timezone.localtime():%Y%m%d-%H%M%S}"
    aside.mkdir(parents=True)
    connections.close_all()
    live = _db_path()
    # 1. What is there now, set aside: a copy of the database and the files folder as it is.
    old = sqlite3.connect(live)
    keep = sqlite3.connect(aside / DB_NAME)
    with keep:
        old.backup(keep)
    keep.close()
    old.close()
    media = _media()
    if media.exists():
        shutil.move(str(media), str(aside / "files"))
    media.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path) as zf:
        # 2. The files.
        for item in zf.infolist():
            if item.filename.startswith("files/") and not item.is_dir():
                target = media / item.filename[len("files/"):]
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(item) as fh, open(target, "wb") as out:
                    shutil.copyfileobj(fh, out)
        # 3. The database: copied page by page into the one in use, so the app's other workers see it at once.
        with tempfile.TemporaryDirectory(dir=data) as tmp:
            incoming = Path(tmp) / DB_NAME
            with zf.open(DB_NAME) as fh, open(incoming, "wb") as out:
                shutil.copyfileobj(fh, out)
            src = sqlite3.connect(incoming)
            dst = sqlite3.connect(live, timeout=30)
            with dst:
                src.backup(dst)
            dst.close()
            src.close()
    connections.close_all()
    # 4. An older copy is brought up to date.
    call_command("migrate", interactive=False, verbosity=0)
    info["aside"] = aside
    return info
