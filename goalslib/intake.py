"""Intake (design 2): `goals add document|objective|line|authority FILE...` reads TOML (or JSON) files read as HOSTILE input and
stores each as a record.

Nothing in a file is trusted. Each field is read by its own closed rule: a field of the wrong type, missing, odd or too long is
a gap note or a default (design 2.4), never a refusal and never a traceback. A file is left out only when it cannot be read as
a record of its kind: it is not valid TOML or JSON, it is not a table, or it says a `schema` that is not the kind's (design
2.3); and when it cannot be read at all: it is too large, is a link or not a regular file, or is not there. Each such file is
named with its reason. The same content is not stored twice (the hash of the fields a person gave). IDs are the highest number
plus one, in the order of the sorted file names. A record is written once, whole, never over another (goalslib.write). A body
file named by a document is read as hostile text, capped, cleaned of control characters and stored beside the record.

The library reads the files it is given and writes its own records under the data folder, and nothing else.
"""

import hashlib
import json
import os
import tomllib
import unicodedata

from . import checkhook, contract, snapshot, text, write
from .canon import dumps, sha256
from .files import Unreadable, read_file, read_prefix
from .model import (BODY_BYTES, CONTENT_FIELDS, DECISIONS_CAP, DEFAULT_ROWS, GAP, GAP_FIELD, GAP_NOTES_CAP, GATES, INPUT_KEYS,
                    INTAKE_FILES_CAP, KINDS, LEVELS, LIBRARIES, MEASURES_CAP, NOTE_CAP, OBJECTIVES_CAP, OTHER, ROWS_CAP,
                    TEXT_CAP)
from .store import FILE_NAME

UNKNOWN_SHOWN = 5
LIBRARY_TOKEN = __import__("re").compile(r"[a-z][a-z0-9]{1,15}")


def parse(raw, kind):
    """The table of an input file, or Unreadable (the three unreadable cases of design 2.3)."""
    try:
        said = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Unreadable("is not valid TOML or JSON") from None
    try:
        document = tomllib.loads(said)
    except (ValueError, RecursionError, OverflowError):
        try:
            document = json.loads(said)
        except (ValueError, RecursionError):
            raise Unreadable("is not valid TOML or JSON") from None
    if not isinstance(document, dict):
        raise Unreadable("is not a table")
    schema = document.get("schema")
    if "schema" in document and schema != KINDS[kind][1]:
        raise Unreadable(f"does not say schema = \"{KINDS[kind][1]}\"")
    return document


def clean_body(raw):
    """(the body text as stored, whether a hidden or control character was taken out): UTF-8 (a byte that is not is replaced),
    line ends as one line feed, a tab as a space, format and control characters out, ending in one line feed."""
    said = raw.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    kept = "".join(c for c in said if c == "\n" or unicodedata.category(c) not in ("Cf", "Cc", "Cs"))
    out = kept.rstrip("\n")
    return (out + "\n" if out else ""), kept != said.replace("\t", " ")


class Reading:
    """One input table read field by field into the content fields of a record, with the gap notes, defaults and cuts."""

    def __init__(self, kind, document, base, snaps):
        self.kind, self.doc, self.base = kind, document, base
        self.gaps, self.defaults, self.cuts, self.notes = [], [], [], []
        self.body = None
        f = {}
        if kind == "document":
            f["level"] = self.level()
            f["title"] = self.text("title") or ""
            f["issuer"] = self.text("issuer") or ""
            if not f["title"]:
                self.gaps.append(GAP["no_title"])
            if not f["issuer"]:
                self.gaps.append(GAP["no_issuer"])
            f["issued"] = self.date("issued", required=True)
            f["review_date"] = self.date("review_date")
            self.body_file()
            f["body_sha256"] = hashlib.sha256(self.body.encode("utf-8")).hexdigest() if self.body is not None else None
            f["replaces"] = self.ref("replaces", "DOC")
        elif kind == "objective":
            f["statement"] = self.text("statement") or ""
            if not f["statement"]:
                self.gaps.append(GAP["no_statement"])
            f["level"] = self.level()
            f["parent_document"] = self.ref("parent_document", "DOC")
            if f["parent_document"] is None:
                self.gaps.append(GAP["no_parent_document"])
            f["parent_objective"] = self.ref("parent_objective", "OBJ")
            f["measures"] = self.measures()
            if not f["measures"]:
                self.gaps.append(GAP["no_measure"])
            f["replaces"] = self.ref("replaces", "OBJ")
        elif kind == "line":
            f["name"] = self.text("name") or ""
            if not f["name"]:
                self.gaps.append(GAP["no_name"])
            f["objectives"] = self.objectives()
            if not f["objectives"]:
                self.gaps.append(GAP["no_line_objectives"])
            f["end_state"] = self.text("end_state") or ""
            if not f["end_state"]:
                self.gaps.append(GAP["no_end_state"])
            f["replaces"] = self.ref("replaces", "LOE")
        else:
            f["role"] = self.text("role") or ""
            if not f["role"]:
                self.gaps.append(GAP["no_role"])
            f["decisions"] = self.entries()
            if not f["decisions"]:
                self.gaps.append(GAP["no_scope"])
            f["issued_by"] = self.ref("issued_by", "DOC")
            if f["issued_by"] is None:
                self.gaps.append(GAP["no_issuer_document"])
            f["valid_from"] = self.date("valid_from")
            f["valid_until"] = self.date("valid_until")
            f["delegable"] = self.delegable()
            f["replaces"] = self.ref("replaces", "AUT")
            checked, catalogue, item_sha, gaps, defaults = snapshot.check(f["decisions"], snaps)
            self.gaps += gaps
            self.defaults += defaults
            self.refs = (checked, catalogue, item_sha)
        self.unknown_keys()
        self.source = f
        self.content_hash = sha256({key: f[key] for key in CONTENT_FIELDS[kind]})

    # ---- fields -----------------------------------------------------------------------------------------------------

    def text(self, field, cap=TEXT_CAP):
        """One line of a text field; None where it is absent, not a text, or empty after the reading."""
        if field not in self.doc:
            return None
        value = self.doc[field]
        if not isinstance(value, str):
            self.gaps.append(GAP_FIELD["not_text"].format(f=field))
            return None
        line, cut = text.one_line(value, cap)
        if text.hides(value):
            self.gaps.append(GAP_FIELD["invisible"].format(f=field))
        if cut:
            self.gaps.append(GAP_FIELD["cut_text"].format(f=field))
            self.cuts.append(f"{field} is longer than {TEXT_CAP} characters")
        return line or None

    def date(self, field, required=False):
        if field not in self.doc:
            if required:
                self.gaps.append(GAP_FIELD["missing"].format(f=field))
            return None
        if text.is_date(self.doc[field]):
            return self.doc[field]
        self.gaps.append(GAP_FIELD["not_date"].format(f=field))
        return None

    def ref(self, field, prefix):
        if field not in self.doc:
            return None
        value = self.doc[field]
        if isinstance(value, str) and text.record_id(prefix).fullmatch(value):
            return value
        self.gaps.append(GAP_FIELD["not_id"].format(f=field))
        return None

    def level(self):
        given = self.text("level")
        word = text.fold(given) if given else None
        if word in LEVELS or word == OTHER:
            return word
        self.gaps.append(GAP["level"] if given else GAP_FIELD["missing"].format(f="level"))
        self.defaults.append(DEFAULT_ROWS["level"])
        return OTHER

    def delegable(self):
        if "delegable" not in self.doc:
            self.defaults.append(DEFAULT_ROWS["delegable"])
            return False
        if isinstance(self.doc["delegable"], bool):
            return self.doc["delegable"]
        self.gaps.append(GAP_FIELD["not_bool"].format(f="delegable"))
        self.defaults.append(DEFAULT_ROWS["delegable"])
        return False

    def _rows(self, field):
        """The members of a list field, or [] with a note where it is not a list."""
        if field not in self.doc:
            return []
        if not isinstance(self.doc[field], list):
            self.gaps.append(GAP_FIELD["not_list"].format(f=field))
            return []
        return self.doc[field]

    def _cap(self, field, kept, dropped, cap, what, hid=False, cut=False):
        if dropped:
            self.gaps.append(f"{field}: {dropped} {'entry was' if dropped == 1 else 'entries were'} not usable and left out")
        if hid:
            self.gaps.append(GAP_FIELD["invisible"].format(f=field))
        if cut:
            self.gaps.append(f"cut: an entry of {field} is longer than {TEXT_CAP} characters")
            self.cuts.append(f"an entry of {field} is longer than {TEXT_CAP} characters")
        if len(kept) > cap:
            self.gaps.append(f"cut: {len(kept) - cap} {what} not stored")
            self.cuts.append(f"{len(kept) - cap} {what} not stored")
            kept = kept[:cap]
        return kept

    def measures(self):
        kept, dropped, hid, cut = [], 0, False, False
        for row in self._rows("measures"):
            if not isinstance(row, dict):
                dropped += 1
                continue
            made = {}
            for key in ("name", "target", "observed"):
                value = row.get(key)
                line, was_cut = text.one_line(value)
                hid = hid or text.hides(value)
                cut = cut or was_cut
                made[key] = line
            if made["name"]:
                kept.append(made)
            else:
                dropped += 1
        return self._cap("measures", kept, dropped, MEASURES_CAP, "measures", hid, cut)

    def objectives(self):
        kept, dropped = [], 0
        for entry in self._rows("objectives"):
            line = text.one_line(entry)[0] if isinstance(entry, str) else ""
            if text.record_id("OBJ").fullmatch(line):
                kept.append(line)
            else:
                dropped += 1
        return self._cap("objectives", kept, dropped, OBJECTIVES_CAP, "objectives")

    def entries(self):
        kept, dropped, hid, cut, unknown_library = [], 0, False, False, False
        for row in self._rows("decisions"):
            if not isinstance(row, dict):
                dropped += 1
                continue
            library = text.fold(row.get("library")) if isinstance(row.get("library"), str) else ""
            gate = text.fold(row.get("gate")) if isinstance(row.get("gate"), str) else ""
            scope, was_cut = text.one_line(row.get("scope"))
            hid = hid or text.hides(row.get("scope"))
            cut = cut or was_cut
            if LIBRARY_TOKEN.fullmatch(library) and gate in GATES and scope:
                kept.append({"library": library, "gate": gate, "scope": scope})
                unknown_library = unknown_library or library not in LIBRARIES
            else:
                dropped += 1
        if unknown_library:
            self.gaps.append(GAP["library"])
        return self._cap("decisions", kept, dropped, DECISIONS_CAP, "decision entries", hid, cut)

    def body_file(self):
        if "body_file" not in self.doc:
            return
        name = self.doc["body_file"]
        if not isinstance(name, str):
            self.gaps.append(GAP_FIELD["not_text"].format(f="body_file"))
            return
        if not FILE_NAME.fullmatch(name) or self.base is None:
            self.gaps.append("body_file must be a plain file name beside the record file, left out")
            return
        try:
            raw, more = read_prefix(os.path.join(self.base, name), BODY_BYTES)
        except Unreadable as bad:
            self.gaps.append(GAP["body_missing"] if str(bad) == "is not there" else f"body_file {bad}, left out")
            return
        self.body, hid = clean_body(raw)
        if len(self.body.encode("utf-8")) > BODY_BYTES + 1:
            # a byte that is not UTF-8 is replaced by three: the content stored is capped like the source (design 2.5)
            self.body = self.body.encode("utf-8")[:BODY_BYTES].decode("utf-8", "ignore").rstrip("\n") + "\n"
            more = True
        if hid:
            self.gaps.append(GAP_FIELD["invisible"].format(f="body_file"))
        if more:
            self.gaps.append(GAP["body_cut"])
            self.notes.append(GAP["body_cut"])
            self.cuts.append("the body file was cut")

    def unknown_keys(self):
        extra = sorted(key for key in self.doc if key not in INPUT_KEYS[self.kind])
        if extra:
            names = ", ".join(text.one_line(key, 40)[0] for key in extra[:UNKNOWN_SHOWN])
            if len(extra) > UNKNOWN_SHOWN:
                names += f" and {len(extra) - UNKNOWN_SHOWN} more"
            self.gaps.append(f"{len(extra)} unknown {'key' if len(extra) == 1 else 'keys'} ignored: {names}")

    def kept_gaps(self):
        """(the gap notes a record holds, how many were dropped by the cap)."""
        found = list(dict.fromkeys(self.gaps))
        return found[:GAP_NOTES_CAP], max(0, len(found) - GAP_NOTES_CAP)


def build(reading, ident, date):
    """(the record, the body text or None): the fields as read, the notes, the hashes."""
    gaps, _ = reading.kept_gaps()
    record = {"schema": KINDS[reading.kind][1], "id": ident, **reading.source}
    if reading.kind == "document":
        record["body_file"] = f"{ident}-body.md" if reading.body is not None else None
    if reading.kind == "authority":
        record["references_checked"], record["catalogue"], record["item_sha256"] = reading.refs
    record.update({"defaults": list(dict.fromkeys(reading.defaults)), "gap_notes": gaps, "created": date,
                   "content_hash": reading.content_hash})
    return record, reading.body


def _name(path):
    base = os.path.basename(os.fspath(path).rstrip("/")) or "?"
    return text.shown_class(base, 100)


def _more(notes):
    if len(notes) <= NOTE_CAP:
        return notes
    return notes[:NOTE_CAP] + [f"and {len(notes) - NOTE_CAP} more notes"]


def _name_key(path):
    return os.path.basename(os.fspath(path).rstrip("/"))


def run(library, root, kind, files, date, snaps):
    """(the answer, the exit code). root is the data folder to write to, or None: then nothing is written and the IDs are those
    it would take."""
    command = "add"
    if kind not in INPUT_KEYS:
        return _refuse("bad-input", f"kind must be one of: {', '.join(INPUT_KEYS)}", library)
    if not text.is_date(date):
        return _refuse("bad-input", "date must be a real calendar date written YYYY-MM-DD", library)
    store = library.store
    if root is not None and store.duplicates[kind]:
        return _refuse("rejected", f"two files hold one {kind} ID: nothing is stored until a person removes one of them",
                       library)
    ordered = sorted(files, key=lambda path: (_name_key(path), os.fspath(path)))
    left = max(0, len(ordered) - INTAKE_FILES_CAP)
    ordered = ordered[:INTAKE_FILES_CAP]
    seen = {}
    for record in store.ordered(kind):
        seen.setdefault(sha256({key: record.fields[key] for key in CONTENT_FIELDS[kind]}), record.id)
    number = store.numbers[kind]
    rows, notes, stored, cut_count, plan, depends = [], [], [], 0, [], {}
    for position, path in enumerate(ordered, 1):
        name, _, withheld = _name(path)
        if withheld:
            notes.append(f"withheld: the name of file {position} ({withheld})")
        row = {"n": position, "file": name, "result": None, "id": None, "of": None, "reason": None, "gaps": []}
        rows.append(row)
        try:
            reading = Reading(kind, parse(read_file(path), kind), os.path.dirname(os.path.abspath(os.fspath(path))), snaps)
        except Unreadable as bad:
            row.update(result="unreadable", reason=str(bad))
            notes.append(f"file {position} ({name}): {bad}")
            continue
        gaps, dropped = reading.kept_gaps()
        row["gaps"] = [text.shown(g)[0] for g in gaps]
        for said in reading.notes:
            if said not in notes:
                notes.append(said)
        if reading.cuts or dropped:
            cut_count += len(set(reading.cuts)) + bool(dropped)
            what = list(dict.fromkeys(reading.cuts)) + ([f"{dropped} gap notes not stored"] if dropped else [])
            notes.append(f"cut: file {position} ({name}): {', '.join(what)}")
        if reading.content_hash in seen:
            row.update(result="duplicate", of=seen[reading.content_hash])
            notes.append(f"file {position} ({name}): duplicate: content hash matches {seen[reading.content_hash]}, not stored")
            continue
        number += 1
        ident = f"{KINDS[kind][2]}-{number:04d}"
        plan.append((row, reading))
        seen[reading.content_hash] = ident
        stored.append(ident)
        row.update(result="stored" if root is not None else "would-store", id=ident)
        # the gaps that depend on other records are stated, never stored (K19)
        depends[ident] = []
        if kind == "line":
            for obj in reading.source["objectives"]:
                if obj not in store.records["objective"]:
                    depends[ident].append(GAP["line_missing"].format(x=obj))
        if kind == "objective" and reading.source["parent_document"] not in (None, *store.records["document"]):
            depends[ident].append(GAP["dangling"].format(what="objective", kind="document",
                                                         x=reading.source["parent_document"]))
    # a record that another file of this call replaces is superseded when the call ends: it has no gap of this kind (K6)
    replaced_here = {reading.source.get("replaces") for _, reading in plan}
    for row, _ in plan:
        if row["id"] not in replaced_here:
            row["gaps"] += depends[row["id"]]
    if root is not None and plan:
        built = [build(reading, row["id"], date) for row, reading in plan]
        planned = []
        for record, body in built:
            planned.append((KINDS[kind][0], f"{record['id']}.json", dumps(record)))
            if body is not None:
                planned.append((KINDS[kind][0], record["body_file"], body))
        try:
            write.guard(root, planned)
        except write.Refused as refused:
            return _refuse("rejected", "the checker refuses what would be stored, so nothing was stored", library,
                           refused.problems)
        top, folder, kept = number, None, []
        for row, reading in plan:
            while True:
                made = None
                try:
                    if folder is None:
                        folder = write.folder(root, KINDS[kind][0])
                    record, body = build(reading, row["id"], date)
                    if body is not None:
                        write.once(folder, record["body_file"], body)
                        made = os.path.join(folder, record["body_file"])
                    write.once(folder, f"{record['id']}.json", dumps(record))
                    break
                except FileExistsError:
                    # the number was taken since the folder was read: the next one is highest plus one
                    if made is not None:
                        try:
                            os.unlink(made)      # the body this call just wrote, so the next number is clean
                        except OSError:
                            pass
                    top += 1
                    row["id"] = f"{KINDS[kind][2]}-{top:04d}"
                    stored[len(kept)] = row["id"]
                except (OSError, write.FolderError):
                    return _refuse("rejected", f"{row['id']} could not be written, so nothing more was stored; records "
                                   f"stored before it are kept: {', '.join(kept) or 'none'}", library)
            kept.append(row["id"])
    readable = len([row for row in rows if row["result"] != "unreadable"])
    unreadable = len(rows) - readable
    if rows and not readable:
        problems = _more([f"file {row['n']} ({row['file']}): {row['reason']}" for row in rows])
        document = contract.failure(command, "bad-input", f"no file could be read as a {KINDS[kind][1]} record",
                                    problems=problems, private=library.private,
                                    notes=[n for n in notes if n.startswith("withheld:")])
        return document, contract.exit_of(document)
    if left:
        notes.append(f"cut: {left} files not processed")
    if root is None:
        notes.append("nothing was stored: no --data folder was given; the IDs shown are those it would take")
    if not rows:
        notes.append("no file was given: nothing stored")
    duplicates = len([row for row in rows if row["result"] == "duplicate"])
    data = {"written": root is not None, "kind": kind, "stored": len(stored), "duplicates": duplicates,
            "unreadable": unreadable, "total": len(rows), "files": rows[:ROWS_CAP], "more": left + cut_count}
    data["text"] = _text_form(data)
    cut = bool(left) or cut_count > 0 or (snaps.cut and kind == "authority")
    if kind == "authority":
        notes = snaps.notes + notes           # a snapshot that could not be used is named, and the answer is incomplete
    document = contract.answer(command, data, notes=_more(notes), cut=cut, private=library.private)
    return document, contract.exit_of(document, bool(unreadable) or cut or (snaps.problem and kind == "authority"))


def _text_form(data):
    lines = []
    for row in data["files"]:
        lines.append(f"{row['n']}  {row['file']}  {row['result']}" + (f"  {row['id']}" if row["id"] else "")
                     + (f"  of {row['of']}" if row["of"] else "") + (f"  {row['reason']}" if row["reason"] else ""))
        lines += [f"    gap: {text.one_line(g)[0]}" for g in row["gaps"]]
    verb = "stored" if data["written"] else "would store"
    lines.append(f"{verb}: {data['stored']}; duplicates: {data['duplicates']}; unreadable: {data['unreadable']}")
    return "\n".join(lines)


def _refuse(code, message, library, problems=()):
    document = contract.failure("add", code, message, problems=list(problems)[:20], private=library.private)
    return document, contract.exit_of(document)
