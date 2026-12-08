"""One record as it may be shown: every text from a record is read as one printable line, with limits, and then screened
(design 9.1 to 9.4). The sections of an item, its title, its status line and its safe form are made here; nothing else reads
a record's text for showing.
"""

from . import text
from .model import BODY_LINES_SHOWN, CONFLICTS_SHOWN, KIND_ORDER, LIST_CAP, TEXT_CAP

TITLES = {"summary": "Summary", "body": "Body", "objectives": "Objectives", "gaps": "Gaps and defaults",
          "statement": "Statement", "measures": "Measures", "end_state": "End state", "decisions": "Decisions it covers",
          "references": "References", "reason": "Reason"}
SECTIONS = {
    "document": ("summary", "body", "objectives", "gaps"),
    "objective": ("summary", "statement", "measures", "gaps"),
    "line": ("summary", "objectives", "end_state", "gaps"),
    "authority": ("summary", "decisions", "references", "gaps"),
    "decision": ("summary", "reason"),
}
ACTION_EFFECT = "read-only"


class Shown:
    """Reads texts as lines and keeps the notes that say what was cut. A note is said once."""

    def __init__(self):
        self.notes = []

    def note(self, said):
        if said not in self.notes:
            self.notes.append(said)

    def line(self, value, label, cap=TEXT_CAP):
        line, cut, withheld = text.shown_class(value, cap)
        if cut:
            self.note(f"cut: {label} is longer than {cap} characters")
        if withheld:
            self.note(f"withheld: {label} ({withheld})")
        return line

    def lines(self, values, label, cap=TEXT_CAP):
        """The entries of a list, each one line; no more than LIST_CAP of them."""
        if len(values) > LIST_CAP:
            self.note(f"cut: {label} has {len(values)} entries; {LIST_CAP} are shown")
        return [self.line(value, label, cap) for value in values[:LIST_CAP]]

    def value(self, value, label):
        """A field's value in a form that holds only lines, whole numbers, booleans and nothing."""
        if isinstance(value, str):
            return self.line(value, label)
        if isinstance(value, list):
            if len(value) > LIST_CAP:
                self.note(f"cut: {label} has {len(value)} entries; {LIST_CAP} are shown")
            return [self.value(inner, label) for inner in value[:LIST_CAP]]
        if isinstance(value, dict):
            return {self.line(key, label, 100): self.value(inner, label) for key, inner in sorted(value.items())}
        return value


def _yes(flag):
    return "yes" if flag else "no"


def title(record, shown):
    f = record.fields
    label = f"the title of {record.id}"
    if record.kind == "document":
        return shown.line(f["title"], label) or "(no title)"
    if record.kind == "objective":
        return shown.line(f["statement"], label) or "(no statement)"
    if record.kind == "line":
        return shown.line(f["name"], label) or "(no name)"
    if record.kind == "authority":
        return shown.line(f["role"], label) or "(no role)"
    return f"{f['decision'] or 'an unknown decision'} of {shown.line(f['target'], label, 100)}"


def level_of(record):
    return record.fields.get("level")


def gap_lines(record, derived, shown):
    """(the gaps of a record, its defaults): the gaps the records present show, then the notes stored on it (screened), each
    once; the defaults rows stored on it (design 2.4), which are not gaps."""
    out = list(derived.gaps(record))
    ident = record.id
    if record.kind == "authority" and len(derived.conflicts_of(ident)) > CONFLICTS_SHOWN:
        shown.note(f"cut: {ident} conflicts with {len(derived.conflicts_of(ident))} authorities; {CONFLICTS_SHOWN} are shown")
    for item in shown.lines(record.fields.get("gap_notes", []), f"gap_notes of {ident}"):
        if item not in out:
            out.append(item)
    defaults = list(dict.fromkeys(shown.lines(record.fields.get("defaults", []), f"defaults of {ident}")))
    return out, defaults


def sections(record, derived, shown, body=None):
    """{section name: the lines of it} for the sections the record has something under, in the order of SECTIONS."""
    f, ident, store = record.fields, record.id, derived.store
    out = {}

    def say(name, key, value, cap=TEXT_CAP):
        out.setdefault(name, []).append(f"{key}: {shown.line(value, f'{key} of {ident}', cap)}")

    def gaps():
        found, defaults = gap_lines(record, derived, shown)
        if found or defaults:
            out["gaps"] = found + [f"default: {d}" for d in defaults]

    if record.kind != "decision":
        say("summary", "state", derived.state[ident])
        flags = derived.flags(record)
        if flags:
            say("summary", "flags", ", ".join(flags))
        if f["replaces"]:
            say("summary", "replaces", f["replaces"])
    if record.kind == "document":
        for key in ("level", "title", "issuer", "issued", "review_date", "created"):
            say("summary", key, f[key] if f[key] is not None else "none")
        if f["body_file"]:
            say("summary", "body_sha256", f["body_sha256"])
            lines = (body or "").splitlines()
            shown_lines = lines[:BODY_LINES_SHOWN]
            if len(lines) > BODY_LINES_SHOWN:
                shown.note(f"cut: the body of {ident} has {len(lines)} lines; {BODY_LINES_SHOWN} are shown")
            out["body"] = [shown.line(line, f"a line of the body of {ident}") for line in shown_lines]
        out["objectives"] = [o.id for o in store.ordered("objective") if o.fields["parent_document"] == ident
                             and o.id not in derived.superseded] or []
        if not out["objectives"]:
            del out["objectives"]
        gaps()
    elif record.kind == "objective":
        for key in ("level", "parent_document", "parent_objective", "created"):
            say("summary", key, f[key] if f[key] is not None else "none")
        if f["statement"]:
            out["statement"] = [shown.line(f["statement"], f"statement of {ident}")]
        for row in f["measures"][:LIST_CAP]:
            label = f"a measure of {ident}"
            out.setdefault("measures", []).append(
                f"{shown.line(row['name'], label)} | target: {shown.line(row['target'], label)} | "
                f"observed: {shown.line(row['observed'], label)}")
        if len(f["measures"]) > LIST_CAP:
            shown.note(f"cut: measures of {ident} has {len(f['measures'])} entries; {LIST_CAP} are shown")
        gaps()
    elif record.kind == "line":
        say("summary", "created", f["created"])
        for obj in shown.lines(f["objectives"], f"objectives of {ident}", 100):
            out.setdefault("objectives", []).append(obj)
        if f["end_state"]:
            out["end_state"] = [shown.line(f["end_state"], f"end_state of {ident}")]
        gaps()
    elif record.kind == "authority":
        for key in ("role", "valid_from", "valid_until", "created"):
            say("summary", key, f[key] if f[key] is not None else "none")
        say("summary", "delegable", _yes(f["delegable"]))
        label = f"a decision entry of {ident}"
        for row in f["decisions"][:LIST_CAP]:
            out.setdefault("decisions", []).append(
                f"{shown.line(row['library'], label, 100)} | {row['gate']} | {shown.line(row['scope'], label)}")
        if f["issued_by"]:
            say("summary", "issued_by", f["issued_by"])
        if f["references_checked"]:
            c = f["catalogue"]
            out["references"] = [f"catalogue: {shown.line(c['library'], f'catalogue of {ident}', 100)} "
                                 f"{shown.line(c['version'], f'catalogue of {ident}', 100)}",
                                 f"catalogue_sha256: {c['content_sha256']}", f"item_sha256: {f['item_sha256']}"]
        else:
            out["references"] = ["not checked: no reference of this record is shown to be an item of a catalogue"]
        gaps()
    else:
        for key in ("target", "decision", "by", "date"):
            say("summary", key, f[key])
        say("summary", "standing", derived.standing[ident])
        if f["reason"]:
            out["reason"] = [shown.line(f["reason"], f"reason of {ident}")]
    return {name: out[name] for name in SECTIONS[record.kind] if name in out}


def safe_record(record, derived, shown):
    """The record as a form that holds only lines, numbers and booleans, with its computed words beside it."""
    fields = {key: shown.value(value, f"{key} of {record.id}") for key, value in sorted(record.fields.items())}
    fields["id"] = record.id
    return fields


def state_of(record, derived):
    return None if record.kind == "decision" else derived.state[record.id]


def status_line(record, derived):
    word = derived.trust(record)
    state = state_of(record, derived)
    if state is not None:
        flags = derived.flags(record)
        return f"status: {word}; state: {state}" + (f"; flags: {', '.join(flags)}" if flags else "")
    return f"status: {word}; standing: {derived.standing[record.id]}"


def order(records):
    """Records of any kinds in the order documents, objectives, lines, authorities, decisions, each by number."""
    return sorted(records, key=lambda r: (KIND_ORDER.index(r.kind), r.number))
