"""Phone numbers: how they are shown, dialled and filed.

Numbers are kept as typed. Cape Verde numbers (7 digits) are shown as "(+238) 991 23 45".
A direct line made of the office prefix and an extension (333 + 4099) is filed as the extension 4099:
the prefix is implied. Each contact has its own prefix (Collaborator.phone_prefix; new contacts get the
technician's default from Preferences); the server setting NOESIS_PHONE_DIRECT_LINE is the fallback.
Whether extensions are shown with their prefix ("333 4099") is the technician's choice (SHOW_PREFIX,
set per request by accounts.middleware.UserPreferencesMiddleware).
"""
import re
from contextvars import ContextVar

from django.conf import settings

# Show extensions with their prefix: "333 4099" rather than "4099".
SHOW_PREFIX = ContextVar("show_phone_prefix", default=False)
# With the prefix shown, also the country code in front: (+238) 333 40 99 (accounts.User.show_phone_country).
SHOW_COUNTRY = ContextVar("show_phone_country", default=False)

NATIONAL_LENGTH = 7


# Between two numbers written in one box: "4009 / 4015", "4009, 4015", "4009 ou 4015".
SEPARATORS = re.compile(r"\s*(?:[/,;|]|\s(?:ou|or|e|and)\s)\s*", re.IGNORECASE)
EMAIL_SEPARATORS = re.compile(r"[\s,;/|]+")


def split(text):
    """The numbers written in one box, each on its own: "4009 / 4015" → ["4009", "4015"]."""
    return [p for p in SEPARATORS.split(str(text or "").strip()) if p.strip()]


def split_emails(text):
    """The addresses written in one box: "a@x.cv; b@x.cv" → ["a@x.cv", "b@x.cv"]."""
    return [p for p in EMAIL_SEPARATORS.split(str(text or "").strip()) if p]


def _digits(number):
    return re.sub(r"\D", "", str(number or ""))


def national(number):
    """The 7-digit national number, or "" when it isn't one (extensions, foreign numbers)."""
    raw, digits = str(number or "").strip(), _digits(number)
    code = settings.PHONE_COUNTRY_CODE
    if digits.startswith("00"):
        digits = digits[2:]
    elif not raw.startswith("+") and len(digits) == NATIONAL_LENGTH:
        return digits
    if digits.startswith(code) and len(digits) == len(code) + NATIONAL_LENGTH:
        return digits[len(code):]
    return ""


def is_short(number):
    """An extension: a few digits, not a full number."""
    raw, digits = str(number or "").strip(), _digits(number)
    return bool(digits) and len(digits) <= 5 and not raw.startswith("+") and not national(number)


def direct_line(number, prefix=""):
    """The whole direct line an extension stands for, as people read it (4099 with 333 → 333 40 99), or ""."""
    if prefix and is_short(number):
        whole = _digits(prefix) + _digits(number)
        if len(whole) == NATIONAL_LENGTH:
            return f"{whole[:3]} {whole[3:5]} {whole[5:]}"
    return ""


def display(number, prefix=""):
    """(+238) 991 23 45 for national numbers; an extension as its whole line (333 40 99) when the technician
    shows prefixes and the contact has one; anything else as typed."""
    if SHOW_PREFIX.get() and direct_line(number, prefix):
        return with_country(direct_line(number, prefix))
    n = national(number)
    if not n:
        return str(number or "").strip()
    return f"(+{settings.PHONE_COUNTRY_CODE}) {n[:3]} {n[3:5]} {n[5:]}"


def with_country(line):
    """(+238) 333 40 99 when the technician shows the country code on extensions; else the line as is."""
    return f"(+{settings.PHONE_COUNTRY_CODE}) {line}" if line and SHOW_COUNTRY.get() else line


def copy_text(number, prefix=""):
    """What the copy button puts on the clipboard: an extension with a prefix is copied as the whole
    direct line (333 40 99, with the country code when that is shown), whether or not the prefix is
    shown; anything else as it is displayed."""
    return with_country(direct_line(number, prefix)) or display(number, prefix)


def tel_uri(number, prefix=""):
    """tel:+2389912345; an extension with a prefix dials the whole direct line; otherwise the digits as typed."""
    if prefix and is_short(number):
        whole = _digits(prefix) + _digits(number)
        if len(whole) == NATIONAL_LENGTH:
            return f"tel:+{settings.PHONE_COUNTRY_CODE}{whole}"
    n = national(number)
    return f"tel:+{settings.PHONE_COUNTRY_CODE}{n}" if n else "tel:" + _digits(number)


def extension(number, prefix=""):
    """The extension a direct line stands for (3334099 → 4099 with the prefix 333), or "" when it isn't one.
    Without a prefix, or when the number doesn't start with it, the server setting decides."""
    n, p = national(number), _digits(prefix)
    if p and n.startswith(p) and len(n) > len(p):
        return n[len(p):]
    m = re.fullmatch(settings.PHONE_DIRECT_LINE, n)
    return m.group(1) if m else ""


def guess_kind(number):
    """The type a newly saved number most likely is."""
    if extension(number) or len(_digits(number)) <= 5:
        return "extension"
    n = national(number)
    return "mobile" if n[:1] in ("5", "9") else "institutional"
