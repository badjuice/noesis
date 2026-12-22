"""Phone numbers: how they are shown, dialled and filed.

Numbers are kept as typed. Cape Verde numbers (7 digits) are shown as "(+238) 991 23 45".
A direct line made of the office prefix and an extension (333 + 4099) is filed as the extension 4099:
the prefix is implied. Both are settings (NOESIS_PHONE_COUNTRY_CODE, NOESIS_PHONE_DIRECT_LINE).
"""
import re

from django.conf import settings

NATIONAL_LENGTH = 7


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


def display(number):
    """(+238) 991 23 45 for national numbers; anything else as typed."""
    n = national(number)
    if not n:
        return str(number or "").strip()
    return f"(+{settings.PHONE_COUNTRY_CODE}) {n[:3]} {n[3:5]} {n[5:]}"


def tel_uri(number):
    """tel:+2389912345, or tel: with the digits as typed (extensions dial as they are)."""
    n = national(number)
    return f"tel:+{settings.PHONE_COUNTRY_CODE}{n}" if n else "tel:" + _digits(number)


def extension(number):
    """The extension a direct line stands for (3334099 → 4099), or "" when it isn't one."""
    m = re.fullmatch(settings.PHONE_DIRECT_LINE, national(number))
    return m.group(1) if m else ""


def guess_kind(number):
    """The type a newly saved number most likely is."""
    if extension(number) or len(_digits(number)) <= 5:
        return "extension"
    n = national(number)
    return "mobile" if n[:1] in ("5", "9") else "institutional"
