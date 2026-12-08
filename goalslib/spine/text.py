"""Text from anywhere is held to one printable line, with a limit, before anything else is done with it."""

import datetime
import hashlib
import re
import unicodedata

from . import danger

TEXT_CAP = 400
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:@-]{0,99}")
HEX = re.compile(r"[0-9a-f]{64}")
TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
_FORM = re.compile(r"x-[0-9a-f]{16}")


def is_time(value):
    """A real UTC time written YYYY-MM-DDTHH:MM:SSZ."""
    if not isinstance(value, str) or not TIME.fullmatch(value):
        return False
    try:
        datetime.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return False
    return True


def _fold(value):
    return " ".join(value.split())


def one_line(value, cap=TEXT_CAP):
    """(one printable line, whether it was cut). NFKC; format characters out first, so a zero-width character hides
    nothing; white space folded; other control characters and lone surrogates out; folded again; cut at cap."""
    if not isinstance(value, str):
        return "", False
    value = unicodedata.normalize("NFKC", value)
    value = _fold("".join(c for c in value if unicodedata.category(c) != "Cf"))
    line = _fold("".join(c for c in value if unicodedata.category(c) not in ("Cc", "Cs")))
    return (line, False) if len(line) <= cap else (line[:cap], True)


def is_one_line(value, cap=TEXT_CAP):
    """Whether a text already is its own one-line reading and within the cap."""
    return isinstance(value, str) and value == one_line(value, cap=10 ** 9)[0] and len(value) <= cap


def norm(value):
    """A line of the owner's text as it is matched: one line, spacing and case folded."""
    return one_line(value, cap=10 ** 9)[0].casefold()


def hides(value):
    """Whether the one-line reading takes something out of a text that is not white space."""
    if not isinstance(value, str):
        return False
    return any(unicodedata.category(c) == "Cf" or (unicodedata.category(c) in ("Cc", "Cs") and not c.isspace())
               for c in unicodedata.normalize("NFKC", value))


def shown(value, cap=TEXT_CAP):
    """(the text as it may be shown, whether it was cut): one line, cut, then screened."""
    line, cut = one_line(value, cap)
    return danger.withheld(line, hides(value))[0], cut


def safe_id(value):
    """A value as part of one of ours: itself when it is plainly a token, else `x-` and 16 hex digits of its SHA-256."""
    given = value if isinstance(value, str) else repr(value)
    if TOKEN.fullmatch(given) and not _FORM.fullmatch(given):
        return given
    return "x-" + hashlib.sha256(given.encode("utf-8", "surrogatepass")).hexdigest()[:16]
