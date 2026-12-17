"""Predetermined value pairs. No recognizer imports, page sources or fitted parameters."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import product

VERSION = "amount-panel-v1"
LAYOUTS = ("fixed", "label", "cell")
SCRIPTS = ("ascii", "bangla", "mixed")
FACES = ("Sans-Regular", "Sans-Bold", "Serif-Regular", "Serif-Bold")
CAPTURES = ("lossless", "jpeg78")
EDITS = ("digit", "script", "insert", "delete", "sign", "decimal", "grouping", "leading_zero")
UNSUPPORTED = ("attached_currency", "detached_sign", "split")
DAMAGED = ("faint", "occluded", "stray")
ASCII = "0123456789"
BANGLA = "০১২৩৪৫৬৭৮৯"
FLIP = str.maketrans(ASCII + BANGLA, BANGLA + ASCII)


@dataclass(frozen=True)
class Case:
    layout: str
    script: str
    face: str
    capture: str
    kind: str
    edit: str
    condition: str
    size: int
    currency: str
    prefix: tuple
    suffix: tuple
    printed: str
    altered: str
    changed_first: bool

    @property
    def group(self):
        if self.condition in UNSUPPORTED:
            return "unsupported"
        if self.condition in DAMAGED:
            return "damaged"
        return "clear"


def _group(integer, step):
    parts = [integer[-3:]]
    integer = integer[:-3]
    while integer:
        parts.append(integer[-step:])
        integer = integer[:-step]
    return ",".join(reversed(parts))


def _pair(entropy, script, edit):
    # Build both spellings from the same issued digits. Main changes preserve
    # the grammatical validity of the token, even when they change its length.
    n = 3 + entropy[0] % 6
    if edit == "grouping":
        n = 6 + entropy[0] % 3
    places = 2 if edit == "decimal" else entropy[1] % 3
    raw = str(1 + entropy[2] % 9) + "".join(str(b % 10) for b in entropy[3:n+2+places])
    if edit == "leading_zero" or (edit in ("digit", "script") and entropy[14] % 4 == 0):
        raw = "0" + raw
    digits = "".join((BANGLA if script == "bangla" or
                      (script == "mixed" and (i+entropy[15]) % 2) else ASCII)[int(d)]
                     for i, d in enumerate(raw))
    integer = digits[:-places] if places else digits
    fraction = "." + digits[-places:] if places else ""
    grouped = edit == "grouping" or (edit in ("digit", "script", "sign") and entropy[16] % 2)
    sign = ("-", "−", "+")[entropy[17] % 3] if edit == "sign" or entropy[18] % 4 == 0 else ""
    body = (_group(integer, 2 + entropy[19] % 2) if grouped else integer) + fraction
    old = sign + body
    if edit in ("digit", "script"):
        indices = [i for i, c in enumerate(old) if c.isdigit()]
        i = indices[entropy[20] % len(indices)]
        before = old[i]
        alphabet = BANGLA if before in BANGLA else ASCII
        after = (before.translate(FLIP) if edit == "script"
                 else alphabet[(int(before) + 1 + entropy[21] % 9) % 10])
        new = old[:i] + after + old[i+1:]
    elif edit == "sign":
        new = body
    elif edit == "decimal":
        new = old.replace(".", "")
    elif edit == "grouping":
        new = old.replace(",", "")
    elif edit == "leading_zero":
        new = sign + body[1:]
    else:
        i = len(sign) + entropy[20] % len(integer)
        alphabet = BANGLA if old[i] in BANGLA else ASCII
        new = (old[:i] + alphabet[entropy[21] % 10] + old[i:] if edit == "insert"
               else old[:i] + old[i+1:])
    return old, new


def _key(token):
    """Avoid reusing a magnitude between sources, even with different spelling."""
    raw = token.translate(str.maketrans(BANGLA, ASCII, ",+-−"))
    whole, _, fraction = raw.partition(".")
    return whole.lstrip("0"), fraction.rstrip("0")


def _case(factors, kind, edit, condition, used):
    layout, script, face, capture = factors
    seed = "|".join((VERSION, *factors, kind, edit, condition)).encode()
    for attempt in range(1024):
        entropy = sha256(seed + attempt.to_bytes(2, "big")).digest()
        old, new = _pair(entropy, script, edit)
        keys = {_key(old), _key(new)}
        if keys.isdisjoint(used):
            used.update(keys)
            break
    else:
        raise ValueError("Could not issue distinct synthetic amounts")
    prefix = suffix = ()
    currency = "none"
    if condition == "attached_currency":
        old, new = "৳" + old, "৳" + new
        currency = "attached"
    elif condition == "detached_sign":
        prefix = ("−",)
        old, new = old.lstrip("+-−"), new.lstrip("+-−")
    elif condition == "split":
        # One printed amount split into a separate group and a numeric word.
        prefix = ({"ascii": "17", "bangla": "১৭", "mixed": "১7"}[script],)
    elif kind == "amount":
        currency = ("BDT", "Tk.", "৳", "টাকা", "none")[entropy[22] % 5]
        if currency == "টাকা":
            suffix = (currency,)
        elif currency != "none":
            prefix = (currency,)
    return Case(*factors, kind, edit, condition, (21, 27, 33)[entropy[23] % 3], currency,
                prefix, suffix, old, new, bool(entropy[24] % 2))


def cases():
    used = set()
    for factors in product(LAYOUTS, SCRIPTS, FACES, CAPTURES):
        for kind, edit in product(("amount", "number"), EDITS):
            yield _case(factors, kind, edit, "clear", used)
        for condition in (*UNSUPPORTED, *DAMAGED):
            yield _case(factors, "amount", "digit", condition, used)
