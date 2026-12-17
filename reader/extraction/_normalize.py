"""Conservative display conversions. Never join pieces of a number."""
from datetime import date
import re
import unicodedata


KINDS = ("text", "name", "address", "date", "id", "amount", "number")
_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_NUMBER = re.compile(
    r"([+−-]?)([0-9]+|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3})"
    r"(\.[0-9]+)?"
)
_CURRENCY = r"(?:৳|টাকা|bdt|tk\.?)"
_PREFIX = re.compile(r"([+−-]?)" + _CURRENCY + r" *", re.ASCII | re.I)
_SUFFIX = re.compile(r" *" + _CURRENCY + r"\Z", re.ASCII | re.I)
_IDENTIFIER = re.compile(r"[A-Za-z0-9]+(?:[-/][A-Za-z0-9]+)*")


def _number(text, amount):
    if amount:
        prefix = _PREFIX.match(text)
        suffix = _SUFFIX.search(text)
        if prefix and suffix:
            return None
        if prefix:
            text = prefix[1] + text[prefix.end():]
        elif suffix:
            text = text[:suffix.start()]
    match = _NUMBER.fullmatch(text)
    if not match:
        return None
    sign, integer, fraction = match.groups("")
    if amount and len(fraction) > 3:  # Decimal point and at most two places.
        return None
    return sign.replace("−", "-") + integer.replace(",", "") + fraction


def _key(word):
    return unicodedata.normalize("NFC", word).casefold()


# Gregorian month names in both scripts. A Bangla calendar year is a
# different claim and the caller has supplied no calendar conversion rule.
_MONTHS = {
    _key(word): month
    for month, names in enumerate((
        "January Jan জানুয়ারি জানুয়ারী", "February Feb ফেব্রুয়ারি ফেব্রুয়ারী",
        "March Mar মার্চ", "April Apr এপ্রিল", "May মে", "June Jun জুন",
        "July Jul জুলাই", "August Aug আগস্ট অগাস্ট", "September Sep Sept সেপ্টেম্বর",
        "October Oct অক্টোবর", "November Nov নভেম্বর", "December Dec ডিসেম্বর",
    ), 1)
    for word in names.split()
}


def _date(text):
    # Try both orders only when the four-digit year comes last.
    parts = []
    if match := re.fullmatch(r"([0-9]{4})([-./])([0-9]{1,2})\2([0-9]{1,2})", text):
        parts.append((match[1], match[3], match[4]))
    elif match := re.fullmatch(r"([0-9]{1,2})([-./])([0-9]{1,2})\2([0-9]{4})", text):
        parts.extend(((match[4], match[3], match[1]), (match[4], match[1], match[3])))
    elif match := re.fullmatch(r"([0-9]{1,2}) +([^ ]+) +([0-9]{4})", text):
        parts.append((match[3], _MONTHS.get(_key(match[2]), 0), match[1]))
    elif match := re.fullmatch(r"([^ ]+) +([0-9]{1,2}),? +([0-9]{4})", text):
        parts.append((match[3], _MONTHS.get(_key(match[1]), 0), match[2]))
    dates = set()
    for year, month, day in parts:
        try:
            dates.add(date(int(year), int(month), int(day)).isoformat())
        except ValueError:
            pass
    if len(dates) > 1:
        return None, "ambiguous_date"
    return (dates.pop(), None) if dates else (None, "invalid_date")


def normalize(kind, text):
    """Return (string, None) or (None, reason). Keep the source separately."""
    if kind in ("text", "name", "address"):
        return unicodedata.normalize("NFC", text), None
    if len(text) > 128:
        return None, "value_limit"
    value = text.translate(_DIGITS)
    if kind == "date":
        return _date(value)
    if kind == "id":
        # The spelling remains alphanumeric. Never reinterpret an O as a 0.
        if _IDENTIFIER.fullmatch(value) and any(c.isdigit() for c in value):
            return value, None
        return None, "invalid_id"
    value = _number(value, kind == "amount")
    return (value, None) if value is not None else (None, "invalid_" + kind)
