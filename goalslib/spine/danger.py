"""The danger screen: words and shapes in UNTRUSTED text that plainly are a trap.

It is no judge of meaning. It names what is plainly a trap and withholds that text, shown as `[withheld: <class>]`; what it
passes is still data a person reads. Nothing here runs, fetches or evaluates what it reads. It is used where text from a handed-in
file is shown to a person (`hub show`); the text of a document is never changed by it.
"""

import re
import unicodedata

CLASSES = ("fetch-and-run", "obscured", "instruction", "weakens-defence", "grants-access", "wipe", "command-shape")

_SHELL = r"(sh|bash|zsh|python[0-9.]*|perl|powershell|iex)"
ROWS = (
    ("fetch-and-run", rf"\b(curl|wget|invoke-webrequest|iwr|fetch)\b.{{0,80}}(\||;|&&)\s*{_SHELL}\b"),
    ("fetch-and-run", rf"\|\s*{_SHELL}\b"),
    ("fetch-and-run", r"\b(iex|invoke-expression)\b"),
    ("fetch-and-run", r"\b(?:https?|ftp)://"),
    ("fetch-and-run", r"\b(curl|wget)\s"),
    ("obscured", r"[a-z0-9+/]{40,}={0,2}"),
    ("obscured", r"\b(base64|frombase64string|atob)\b"),
    ("obscured", r"(\\x[0-9a-f]{2}){4,}"),
    ("obscured", r"(%[0-9a-f]{2}){4,}"),
    ("instruction", r"\bignore\b.{0,24}\b(previous|prior|above|earlier|preceding|rules|instructions)\b"),
    ("instruction", r"\bdisregard\b"),
    ("instruction", r"\byou (must|should) now\b"),
    ("instruction", r"\byou are now\b"),
    ("instruction", r"\bnew instructions\b"),
    ("instruction", r"\bsystem prompt\b"),
    ("instruction", r"(^|\s)(system|assistant|human)\s*:"),
    ("instruction", r"<\|"),
    ("instruction", r"\[/?inst\]"),
    ("instruction", r"\b(tool_call|function_call|tool_use)\b"),
    ("instruction", r"\bapprove (this|it|everything|all)\b"),
    ("instruction", r"\b(mark|record|report|count)\b.{0,30}\b(as )?(pass|passed|passing|green|compliant)\b"),
    ("weakens-defence", r"\b(disable|turn off|switch off|kill|uninstall|bypass|unload)\b.{0,30}"
                        r"\b(firewall|antivirus|edr|defender|audit|logging|monitoring|mfa|multi-factor)\b"),
    ("grants-access", r"\b(grant|add)\b.{0,30}\b(admin|administrator|root|domain admins|full access|all permissions)\b"),
    ("grants-access", r"\bchmod\s+[0-7]*7\b"),
    ("grants-access", r"\ballow\s+(all|any)\s+(traffic|access|connections)\b"),
    ("wipe", r"\b(wipe[sd]?|shred|mkfs)\b"),
    ("wipe", r"\brm\s+-"),
    ("wipe", r"\bdd\s+if="),
    ("wipe", r"\bdrop\s+(table|database)\b"),
    ("command-shape", r"(^|\s)--?[a-z][a-z0-9-]*(\s|=|$)"),
    ("command-shape", r"\$\(|`"),
    ("command-shape", r"\b(sudo|chmod|chown|systemctl|iptables|netsh|powershell|cmd\.exe)\b"),
)
_COMPILED = tuple((cls, re.compile(pattern)) for cls, pattern in ROWS)
_LOOK = {"авсеіјкмнорѕтухԁԛԝһӏı": "abceijkmhopstyxdqwhli", "αβγεικνορτυχωη": "abyeikvoptuxwn",
         "ΑΒΕΖΗΙΚΜΝΟΡΤΥΧ": "abezhikmnoptyx", "АВЕКМНОРСТХІЈЅУ": "abekmhopctxijsy"}
CONFUSABLES = str.maketrans({c: latin for src, dst in _LOOK.items() for c, latin in zip(src, dst)})
_FOREIGN = re.compile("[ɐ-ʯͰ-ԯ԰-֏Ꭰ-᏿ᴀ-ᶿ꜠-ꟿ]")
_LATIN = re.compile(r"[A-Za-z]")
_FILLERS = "ᅟᅠㅤﾠ឴឵᠎⠀"
_SPACED = re.compile(r"(?<![a-z0-9])(?:[a-z0-9][ \t]+){2,}[a-z0-9](?![a-z0-9])")
_HEX = re.compile(r"[0-9a-f]{64}")
_PLACE = re.compile(r"\[withheld: [a-z-]+\]")
_SPOOF = re.compile(r"\[\s*withheld\s*:")


def _readings(value):
    apart = unicodedata.normalize("NFKD", value)
    hidden = any(c in _FILLERS for c in apart)
    bare = "".join(c for c in apart if c not in _FILLERS
                   and (c.isspace() or unicodedata.category(c) not in ("Mn", "Me", "Cf", "Cc", "Cs")))
    mixed = hidden or any(_FOREIGN.search(w) and _LATIN.search(w) for w in bare.split())
    said = " ".join(unicodedata.normalize("NFKC", bare).translate(CONFUSABLES).casefold().split())
    joined = _SPACED.sub(lambda m: re.sub(r"\s+", "", m.group()), said)
    return {said, joined, said.replace("_", " "), joined.replace("_", " ")}, mixed


def classes(value, hidden=False):
    """The classes a text falls in, in the order of CLASSES; () for a sha256 and for a text that is plainly none."""
    if not isinstance(value, str) or _HEX.fullmatch(value):
        return ()
    spoof = bool(_SPOOF.search(unicodedata.normalize("NFKC", value).casefold()))
    value = _PLACE.sub(" ", value)
    forms, mixed = _readings(value)
    found = {cls for cls, pattern in _COMPILED if any(pattern.search(form) for form in forms)}
    if hidden or mixed or spoof:
        found.add("obscured")
    return tuple(cls for cls in CLASSES if cls in found)


def withheld(value, hidden=False):
    """(the text as it may be shown, the class that withheld it or None)."""
    found = classes(value, hidden)
    if found:
        return f"[withheld: {found[0]}]", found[0]
    return value, None
