"""The answers (design 6, 8): get, list, gaps, over a data folder of stored records. The command line and the MCP server both
answer with these, so a question gets one answer wherever it is asked. Nothing is written, run or fetched; state, flags, trust
and staleness are derived here on every call from the records present.
"""

import difflib
import re

from . import answer as view, contract, snapshot, state, store, text
from .canon import sha256
from .model import (CONFLICTS_SHOWN, GAP, KIND_ORDER, KINDS, LEVELS, LIST_CAP, NOTE_CAP, NOTES, OTHER, RECORD_KINDS, ROWS_CAP, STATES)

QUERY_CAP = 200
QUERY_WORDS = 10
STATED_WORDS = ("approved-stated", "rejected-stated")


class Refusal(Exception):
    """What a question is answered with when it cannot be answered: a code of the contract and what would be right."""

    def __init__(self, code, message, nearest=()):
        super().__init__(message)
        self.code, self.nearest = code, list(nearest)


class Item:
    """A record as it is shown: its words, its sections as lines, its safe form and the notes of its cuts."""

    def __init__(self, library, record):
        derived = library.derived
        shown = view.Shown()
        self.record, self.id, self.kind = record, record.id, record.kind
        body, self.body_note = (store.read_body(library.store, record) if record.kind == "document" else (None, None))
        self.title = view.title(record, shown)
        self.status = derived.trust(record)
        self.state = view.state_of(record, derived)
        self.standing = derived.standing[record.id] if record.kind == "decision" else None
        self.flags = derived.flags(record) if record.kind != "decision" else []
        self.sections = view.sections(record, derived, shown, body)
        self.gaps, self.defaults = view.gap_lines(record, derived, shown) if record.kind != "decision" else ([], [])
        self.texts = {name: "\n".join(lines) for name, lines in self.sections.items()}
        self.fields = view.safe_record(record, derived, shown)
        self.line = view.status_line(record, derived)
        self.notes = shown.notes + ([self.body_note] if self.body_note else [])
        body = {"id": self.id, "kind": self.kind, "title": self.title, "sections": self.texts, "status": self.status,
                "state": self.state, "standing": self.standing, "flags": self.flags}
        self.sha256 = sha256(body)


class Library:
    def __init__(self, folder, private, as_of=None):
        self.store = store.read(folder)
        self.as_of = as_of
        self.derived = state.derive(self.store, as_of)
        self.private = private
        self._items = {}

    def item(self, record):
        if record.id not in self._items:
            self._items[record.id] = Item(self, record)
        return self._items[record.id]

    def records(self, kinds=KIND_ORDER):
        return view.order(r for kind in kinds for r in self.store.records[kind].values())

    def folder_notes(self):
        """What is odd about the folder, shown up to NOTE_CAP; the rest is counted."""
        notes = self.store.notes + self.derived.notes
        if len(notes) <= NOTE_CAP:
            return notes
        return notes[:NOTE_CAP] + [f"and {len(notes) - NOTE_CAP} more notes about the data folder"]

    def incomplete(self):
        return bool(self.store.notes or self.derived.notes)


def nearest_ids(library, given):
    """Up to three valid IDs near a given one: the numerically nearest of its kind, else the likest text."""
    match = re.fullmatch(r"([A-Za-z]{3})-([0-9]+)", given)
    if match:
        prefix, number = match.group(1).upper(), int(match.group(2))
        for kind, (_, _, known) in KINDS.items():
            if known == prefix:
                records = sorted(library.store.records[kind].values(), key=lambda r: (abs(r.number - number), r.number))
                if records:
                    return [r.id for r in records[:3]]
    return difflib.get_close_matches(given, library.store.ids(), n=3, cutoff=0.5)


def _token(value, name):
    if not isinstance(value, str) or not text.TOKEN.fullmatch(value):
        raise Refusal("bad-input", f"{name} must be a plain token: letters, digits and . _ : - (at most 100)")
    return value


def _limit(value):
    if value is None:
        return ROWS_CAP
    if type(value) is not int or not 1 <= value <= ROWS_CAP:
        raise Refusal("bad-input", f"limit must be a whole number from 1 to {ROWS_CAP}")
    return value


def _query(value):
    if not isinstance(value, str) or not value.strip() or len(value) > QUERY_CAP:
        raise Refusal("bad-input", f"query must be a text of 1 to {QUERY_CAP} characters")
    words = re.findall(r"[a-z0-9]+", text.fold(value))
    if not words:
        raise Refusal("bad-input", "query holds no letter or digit")
    return sorted(set(words))[:QUERY_WORDS]


def as_of_date(value):
    """The --as-of date, or None; Refusal where it is not a real calendar date."""
    if value is None:
        return None
    if not text.is_date(value):
        raise Refusal("bad-input", "as-of must be a real calendar date written YYYY-MM-DD")
    return value


def _notes(library, extra=()):
    return library.folder_notes() + list(extra)


def _validity_note(library):
    return [] if library.as_of is not None else [NOTES["no_as_of"]]


def _related(library, record):
    derived, store_ = library.derived, library.store
    rows = []

    def add(kind, ident, word):
        row = {"id": ident, "kind": kind, "word": word}
        if row not in rows:
            rows.append(row)

    def of(kind, ident):
        found = store_.get(kind, ident)
        return derived.state[ident] if found is not None else "missing"

    f = record.fields
    if record.kind == "document":
        for o in store_.ordered("objective"):
            if o.fields["parent_document"] == record.id:
                add("objective", o.id, derived.state[o.id])
    elif record.kind == "objective":
        if f["parent_document"]:
            add("document", f["parent_document"], of("document", f["parent_document"]))
        if f["parent_objective"]:
            add("objective", f["parent_objective"], of("objective", f["parent_objective"]))
        for o in store_.ordered("objective"):
            if o.fields["parent_objective"] == record.id:
                add("objective", o.id, derived.state[o.id])
        for line in store_.ordered("line"):
            if record.id in line.fields["objectives"]:
                add("line", line.id, derived.state[line.id])
    elif record.kind == "line":
        for ident in f["objectives"]:
            add("objective", ident, of("objective", ident))
    elif record.kind == "authority":
        if f["issued_by"]:
            add("document", f["issued_by"], of("document", f["issued_by"]))
        for other in derived.conflicts_of(record.id)[:CONFLICTS_SHOWN]:
            add("authority", other, derived.state[other])
    else:
        target = store_.find(f["target"]) if f["target"] else None
        if target is not None and target.kind != "decision":
            add(target.kind, target.id, derived.state[target.id])
    for ident in derived.decisions_of(record.id):
        add("decision", ident, derived.standing[ident])
    return rows[:LIST_CAP]


def get(library, ident, section=None, snaps=None):
    """(the answer, whether it is served incomplete)."""
    snaps = snaps or snapshot.load([])
    ident = _token(ident, "id")
    record = library.store.find(ident)
    if record is None:
        if any(ident in found for found in library.store.duplicates.values()):
            raise Refusal("rejected", f"{ident} is in more than one file, so none is served until a person removes one")
        near = nearest_ids(library, ident)
        word = "ID" if len(near) == 1 else "IDs"
        said = f"unknown ID {text.safe_id(ident)}" + (f"; nearest valid {word}: {', '.join(near)}" if near else "")
        raise Refusal("unknown-id", said, near)
    item = library.item(record)
    if section is not None:
        if not isinstance(section, str) or section not in view.SECTIONS[item.kind]:
            raise Refusal("unknown-section", f"unknown section for {ident}; the sections of a {item.kind} are: "
                          f"{', '.join(view.SECTIONS[item.kind])}", view.SECTIONS[item.kind])
        body = item.texts.get(section, "")
        missing = [] if section in item.texts else [section]
    else:
        body = "\n\n".join(f"{view.TITLES[name]}\n" + "\n".join(f"  {line}" for line in item.sections[name])
                           for name in item.sections)
        missing = []
    derived, extra, stale = library.derived, [], False
    related = _related(library, record)
    if item.kind != "decision":
        extra += _validity_note(library)
        if item.state in STATED_WORDS:
            extra.append(NOTES["stated"])
        if derived.stale_decisions(ident):
            extra.append(NOTES["stale"])
            stale = True
        if item.state == "superseded":
            extra.append(f"superseded: {', '.join(derived.replaced_by[ident])} replaces this record; "
                         "a decision on it counts for nothing")
    else:
        if record.fields["decision"] in ("approve", "reject"):
            extra.append(NOTES["stated"])
        if item.standing == "stale":
            extra.append(NOTES["stale"])
            stale = True
    if any(r["word"] in STATED_WORDS for r in related) and NOTES["stated"] not in extra:
        extra.append(NOTES["stated"])      # a stated word is shown beside the record, so say so
    word, said = snaps.staleness(record.fields) if item.kind == "authority" else ("not-applicable", None)
    if said:
        extra.append(said)
    stale = stale or word == "stale" or (item.body_note or "").startswith("stale")
    data = {"id": item.id, "kind": item.kind, "title": item.title, "section": section, "text": body, "missing": missing,
            "state": item.state, "flags": item.flags, "standing": item.standing, "gaps": item.gaps, "defaults": item.defaults,
            "sections": list(item.sections), "related": related, "staleness": word, "sha256": item.sha256,
            "record": item.fields}
    notes = _notes(library, snaps.notes + [n for n in dict.fromkeys(extra)] + item.notes)
    return contract.answer("get", data, trust=contract.trust(item.status, None, item.line), notes=notes,
                           private=library.private), stale or snaps.problem or library.incomplete()


def _row(item, matched=None):
    f = item.record.fields
    row = {"id": item.id, "kind": item.kind, "title": item.title, "status": item.status, "state": item.state,
           "standing": item.standing, "level": f.get("level"), "flags": item.flags, "gaps": item.gaps}
    if matched is not None:
        row["matched"] = matched
    return row


def list_(library, kind=None, level=None, state_word=None, query=None, limit=None, snaps=None):
    snaps = snaps or snapshot.load([])
    if kind is not None and kind not in KIND_ORDER:
        raise Refusal("bad-input", f"kind must be one of: {', '.join(KIND_ORDER)}", KIND_ORDER)
    level = None if level is None else _token(level, "level")
    if state_word is not None and state_word not in STATES:
        raise Refusal("bad-input", f"state must be one of: {', '.join(STATES)}", STATES)
    words = None if query is None else _query(query)
    limit = _limit(limit)
    rows = []
    for record in library.records(KIND_ORDER if kind is None else (kind,)):
        item = library.item(record)
        f = record.fields
        if level is not None and text.fold(f.get("level") or "") != text.fold(level):
            continue
        if state_word is not None and item.state != state_word:
            continue
        matched = None
        if words is not None:
            hay = text.fold(f"{item.id} {item.kind} {item.title} {f.get('level') or ''}")
            matched = [w for w in words if w in hay]
            if len(matched) != len(words):
                continue
        rows.append((item, matched))
    shown = [_row(item, matched) for item, matched in rows[:limit]]
    more = len(rows) - len(shown)
    notes = _notes(library, snaps.notes + [n for item, _ in rows[:limit] for n in item.notes])
    stale, unknown = False, 0
    for item, _ in rows[:limit]:
        if item.kind == "authority":
            word, said = snaps.staleness(item.record.fields)
            if word == "stale":
                notes.append(f"{item.id}: {said}")
                stale = True
            unknown += word == "not-known"
    if unknown:
        notes.append(f"staleness not known for {unknown} checked {'authority' if unknown == 1 else 'authorities'}: no catalogue "
                     "snapshot was supplied for the library, so none is shown as fresh")
    if any(row["state"] in STATED_WORDS for row in shown) or any(row["kind"] == "decision" for row in shown):
        notes.append(NOTES["stated"])
    notes += _validity_note(library)
    data = {"total": len(rows), "items": shown, "more": more}
    return contract.answer("list", data, notes=list(dict.fromkeys(notes)), cut=more > 0,
                           private=library.private), stale or snaps.problem or library.incomplete()


def gap_rows(library):
    """Every record with a gap and every level with nothing in it, in the design's exact wording (design 6): the gaps are the
    library's product, stated and never errors."""
    found = []
    for record in library.records(RECORD_KINDS):
        if record.id in library.derived.superseded:
            continue
        item = library.item(record)
        if item.gaps:
            found.append({"id": item.id, "kind": item.kind, "title": item.title, "state": item.state,
                          "level": record.fields.get("level"), "gaps": item.gaps})
    for level in library.derived.empty_levels():
        found.append({"id": level, "kind": "level", "title": f"level {level}", "state": None, "level": level,
                      "gaps": [GAP["level_empty"].format(x=level)]})
    return found


def gaps(library, limit=None, snaps=None):
    snaps = snaps or snapshot.load([])
    limit = _limit(limit)
    found = gap_rows(library)
    shown = found[:limit]
    more = len(found) - len(shown)
    notes, stale = [], False
    shown_ids = {row["id"] for row in shown}
    for record in library.records(RECORD_KINDS):
        if record.id in shown_ids:
            notes += library.item(record).notes      # what was cut or withheld in a title or a gap shown
            if record.kind == "authority":
                word, said = snaps.staleness(record.fields)
                if word == "stale":
                    stale = True
                    notes.append(f"{record.id}: {said}")
    data = {"total": len(found), "gaps": sum(len(row["gaps"]) for row in found), "items": shown, "more": more}
    if any(row["state"] in STATED_WORDS for row in shown):
        notes.append(NOTES["stated"])      # a stated word is shown beside a record (R18): say so
    notes = _notes(library, snaps.notes + list(dict.fromkeys(notes)) + _validity_note(library))
    return contract.answer("gaps", data, notes=notes, cut=more > 0, private=library.private), \
        stale or snaps.problem or library.incomplete()


def run(lib, command, snaps=None, **arguments):
    """(the answer, the exit code) of a command over a library; a Refusal becomes a failure answer."""
    try:
        if command == "get":
            document, incomplete = get(lib, arguments.get("id"), arguments.get("section"), snaps)
        elif command == "list":
            document, incomplete = list_(lib, arguments.get("kind"), arguments.get("level"), arguments.get("state"),
                                         arguments.get("query"), arguments.get("limit"), snaps)
        elif command == "gaps":
            document, incomplete = gaps(lib, arguments.get("limit"), snaps)
        else:
            raise ValueError(command)
    except Refusal as refusal:
        document, incomplete = contract.failure(command, refusal.code, str(refusal), nearest=refusal.nearest,
                                                private=lib.private), False
    return document, contract.exit_of(document, incomplete)
