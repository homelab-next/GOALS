"""The store: the five kinds of record read from a data folder (design 1.9, 1.10).

Nothing computed is stored and nothing in a file is trusted: a record is read field by field from a closed list, each field
with its type; a field that is missing or of the wrong type is read as its default and counted; a key that is not in the
list (a `state`, say) is reported and ignored. A file that cannot be read as a record of its kind, and every file of an ID
that two files hold, is left out and counted. A folder is read, never changed; no note holds a path, only a name inside the
data folder. A record's hash (`sha256`) is over the keys its schema defines and nothing else (R1, family ruling), so a key
added by hand changes no hash and no state.
"""

import datetime
import json
import os
import re

from . import text
from .canon import sha256
from .model import (BODY_BYTES, CONTENT_FIELDS, DECISION_WORDS, FILE_BYTES, FILES_CAP, GATES, KIND_ORDER, KINDS, LEVELS,
                    OTHER)

HEX = re.compile(r"[0-9a-f]{64}")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
FILE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
UNKNOWN_SHOWN = 5
LEVEL_WORDS = (*LEVELS, OTHER)

# kind -> [(field, how it is read, default)]; every field is held by a record GOALS wrote
SPECS = {
    "document": [
        ("level", ("word", LEVEL_WORDS), OTHER), ("title", "text", ""), ("issuer", "text", ""), ("issued", "date?", None),
        ("review_date", "date?", None), ("body_file", "file?", None), ("body_sha256", "hex?", None),
        ("replaces", ("id?", "DOC"), None), ("defaults", "list", []), ("gap_notes", "list", []), ("created", "date", ""),
        ("content_hash", "hex", "")],
    "objective": [
        ("statement", "text", ""), ("level", ("word", LEVEL_WORDS), OTHER), ("parent_document", ("id?", "DOC"), None),
        ("parent_objective", ("id?", "OBJ"), None), ("measures", "measures", []), ("replaces", ("id?", "OBJ"), None),
        ("defaults", "list", []), ("gap_notes", "list", []), ("created", "date", ""), ("content_hash", "hex", "")],
    "line": [
        ("name", "text", ""), ("objectives", ("ids", "OBJ"), []), ("end_state", "text", ""),
        ("replaces", ("id?", "LOE"), None), ("defaults", "list", []), ("gap_notes", "list", []), ("created", "date", ""),
        ("content_hash", "hex", "")],
    "authority": [
        ("role", "text", ""), ("decisions", "entries", []), ("issued_by", ("id?", "DOC"), None),
        ("valid_from", "date?", None), ("valid_until", "date?", None), ("delegable", "bool", False),
        ("replaces", ("id?", "AUT"), None), ("references_checked", "bool", False), ("catalogue", "catalogue", None),
        ("item_sha256", "hex?", None), ("defaults", "list", []), ("gap_notes", "list", []), ("created", "date", ""),
        ("content_hash", "hex", "")],
    "decision": [
        ("target", "text", ""), ("target_sha256", "hex", ""), ("decision", ("word", DECISION_WORDS), ""),
        ("by", "text", ""), ("date", "date", ""), ("reason", "text?", None)],
}
RESERVED = ("schema", "id")
# fields a record may lack with no note: the check against a snapshot on an authority written without one
OPTIONAL = {("authority", "references_checked"), ("authority", "catalogue"), ("authority", "item_sha256")}


class DataFolderError(Exception):
    """The data folder itself cannot be read."""


class _Bad(Exception):
    """A file that cannot be read as a record; the message is the reason that is said."""


def _no_constant(name):
    raise _Bad("not JSON")


def _pairs(pairs):
    found = dict(pairs)
    if len(found) != len(pairs):
        raise _Bad("a key appears twice")
    return found


def _texts(value):
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _read(how, value):
    """(the value as read, whether it was a good one)."""
    if isinstance(how, tuple):
        kind, arg = how
        if kind == "word":
            return (value, True) if isinstance(value, str) and value in arg else (None, False)
        pattern = text.record_id(arg)
        if kind == "id?":
            return (value, True) if value is None or (isinstance(value, str) and pattern.fullmatch(value)) else (None, False)
        if kind == "ids":
            ok = isinstance(value, list) and all(isinstance(v, str) and pattern.fullmatch(v) for v in value)
            return (list(value), True) if ok else (None, False)
        raise ValueError(how)
    if how == "text":
        return (value, True) if isinstance(value, str) else (None, False)
    if how == "text?":
        return (value, True) if value is None or isinstance(value, str) else (None, False)
    if how == "hex":
        return (value, True) if isinstance(value, str) and HEX.fullmatch(value) else (None, False)
    if how == "hex?":
        return (value, True) if value is None or (isinstance(value, str) and HEX.fullmatch(value)) else (None, False)
    if how == "date":
        return (value, True) if text.is_date(value) else (None, False)
    if how == "date?":
        return (value, True) if value is None or text.is_date(value) else (None, False)
    if how == "bool":
        return (value, True) if isinstance(value, bool) else (None, False)
    if how == "file?":
        return (value, True) if value is None or (isinstance(value, str) and FILE_NAME.fullmatch(value)) else (None, False)
    if how == "list":
        return (list(value), True) if _texts(value) else (None, False)
    if how == "measures":
        ok = isinstance(value, list) and all(isinstance(r, dict) and all(isinstance(r.get(k), str) for k in
                                                                       ("name", "target", "observed")) for r in value)
        return ([{k: r[k] for k in ("name", "target", "observed")} for r in value], True) if ok else (None, False)
    if how == "entries":
        ok = isinstance(value, list) and all(isinstance(r, dict) and all(isinstance(r.get(k), str) for k in
                                                                       ("library", "gate", "scope")) for r in value)
        return ([{k: r[k] for k in ("library", "gate", "scope")} for r in value], True) if ok else (None, False)
    if how == "catalogue":
        if value is None:
            return None, True
        ok = (isinstance(value, dict) and isinstance(value.get("library"), str) and isinstance(value.get("version"), str)
              and isinstance(value.get("content_sha256"), str) and HEX.fullmatch(value["content_sha256"]))
        return ({"library": value["library"], "version": value["version"], "content_sha256": value["content_sha256"]},
                True) if ok else (None, False)
    raise ValueError(how)


class Record:
    """One stored record: the fields it is read as (never `state`, never anything unknown) and its hash."""

    def __init__(self, kind, id, fields, sha256, file):
        self.kind, self.id, self.fields, self.sha256, self.file = kind, id, fields, sha256, file

    @property
    def number(self):
        return int(self.id.rsplit("-", 1)[1])


class Store:
    def __init__(self, root=None):
        self.root = root
        self.records = {kind: {} for kind in KIND_ORDER}
        self.notes = []
        # files left out: unreadable, or of an ID that two files hold, or cut
        self.left_out = 0
        self.duplicates = {kind: set() for kind in KIND_ORDER}
        self.numbers = {kind: 0 for kind in KIND_ORDER}

    def ordered(self, kind):
        return sorted(self.records[kind].values(), key=lambda record: record.number)

    def get(self, kind, id):
        return self.records[kind].get(id)

    def find(self, id):
        """The record whose ID this is, whatever its kind, or None."""
        for kind in KIND_ORDER:
            if id in self.records[kind]:
                return self.records[kind][id]
        return None

    def ids(self):
        return [record.id for kind in KIND_ORDER for record in self.ordered(kind)]

    def next_id(self, kind):
        """The highest number there is, in a record or in the name of a file left out, plus one (design 1.9): a gap is kept."""
        return f"{KINDS[kind][2]}-{self.numbers[kind] + 1:04d}"

    def _left_out(self, name, why, count=1):
        self.notes.append(f"left out: {name}: {why}")
        self.left_out += count


def _name(name):
    return text.shown(name, 100)[0]


def _load(path):
    """The parsed document of a file, or _Bad."""
    try:
        if os.path.getsize(path) > FILE_BYTES:
            raise _Bad("too large")
        with open(path, "rb") as handle:
            raw = handle.read(FILE_BYTES + 1)
    except OSError:
        raise _Bad("not readable") from None
    if len(raw) > FILE_BYTES:
        raise _Bad("too large")
    try:
        said = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise _Bad("not UTF-8") from None
    try:
        document = json.loads(said, object_pairs_hook=_pairs, parse_constant=_no_constant)
    except _Bad:
        raise
    except (ValueError, RecursionError):
        raise _Bad("not JSON") from None
    if not isinstance(document, dict):
        raise _Bad("not an object")
    return document


def known_keys(kind):
    return [field for field, _, _ in SPECS[kind]] + list(RESERVED)


def _record(kind, document):
    """(the ID, the hash of the keys the schema defines) of a document, or _Bad."""
    _, schema, prefix = KINDS[kind]
    if document.get("schema") != schema:
        raise _Bad(f"its schema is not {schema}")
    ident = document.get("id")
    if not isinstance(ident, str) or not text.record_id(prefix).fullmatch(ident):
        raise _Bad(f"its id is not a {prefix} id")
    try:
        digest = sha256({key: document[key] for key in known_keys(kind) if key in document})
    except (ValueError, RecursionError):
        raise _Bad("it cannot be hashed") from None
    return ident, digest


def _fields(store, kind, ident, document):
    fields = {}
    for field, how, default in SPECS[kind]:
        if field not in document:
            if (kind, field) not in OPTIONAL:
                store.notes.append(f"missing field: {field} of {ident}, read as its default")
            fields[field] = default
            continue
        value, good = _read(how, document[field])
        if good:
            fields[field] = value
        else:
            store.notes.append(f"bad value: {field} of {ident}, read as its default")
            fields[field] = default
    if kind == "authority" and fields["references_checked"] and (fields["catalogue"] is None or fields["item_sha256"] is None):
        # a claim of a check that holds nothing to show for it is not believed
        store.notes.append(f"bad value: references_checked of {ident}, read as its default")
        fields["references_checked"] = False
    if kind == "document" and (fields["body_file"] is None) != (fields["body_sha256"] is None):
        store.notes.append(f"bad value: body_file and body_sha256 of {ident} are not both there, read as no body")
        fields["body_file"] = fields["body_sha256"] = None
    if kind in CONTENT_FIELDS and "content_hash" in document and all(f in document for f in CONTENT_FIELDS[kind]):
        try:
            same = sha256({f: document[f] for f in CONTENT_FIELDS[kind]}) == document["content_hash"]
        except (ValueError, RecursionError):
            same = False
        if not same:
            store.notes.append(f"content_hash of {ident} is not the hash of its content")
    extra = sorted(key for key in document if key not in known_keys(kind))
    if extra:
        names = ", ".join(_name(key)[:40] for key in extra[:UNKNOWN_SHOWN])
        if len(extra) > UNKNOWN_SHOWN:
            names += f" and {len(extra) - UNKNOWN_SHOWN} more"
        store.notes.append(f"{len(extra)} unknown {'key' if len(extra) == 1 else 'keys'} in {ident} ignored: {names}")
    return fields


def read(root):
    """The Store of a data folder. DataFolderError where the folder itself cannot be read."""
    if not os.path.isdir(root):
        raise DataFolderError("the data folder cannot be read")
    store = Store(root)
    for kind in KIND_ORDER:
        folder, _, prefix = KINDS[kind]
        path = os.path.join(root, folder)
        if not os.path.lexists(path):
            continue
        if not os.path.isdir(path) or os.path.islink(path):
            store._left_out(folder, "not a folder")
            continue
        try:
            entries = sorted(os.scandir(path), key=lambda entry: entry.name)
        except OSError:
            store._left_out(folder, "not readable")
            continue
        found = {}
        for number, entry in enumerate(entries):
            if number >= FILES_CAP:
                store.notes.append(f"cut: {len(entries) - FILES_CAP} files not read in {folder}")
                store.left_out += len(entries) - FILES_CAP
                break
            label = f"{folder}/{_name(entry.name)}"
            stem = re.fullmatch(prefix + r"-([0-9]+)(?:\..*|-body\.md)", entry.name)
            if stem:
                store.numbers[kind] = max(store.numbers[kind], int(stem.group(1)))
            if kind == "document" and entry.name.endswith("-body.md"):
                continue     # a body file belongs to its record and is read with it
            if not entry.is_file(follow_symlinks=False):
                store._left_out(label, "not a regular file")
                continue
            if not entry.name.endswith(".json"):
                store._left_out(label, "not a .json file")
                continue
            try:
                document = _load(entry.path)
                ident, digest = _record(kind, document)
            except _Bad as bad:
                store._left_out(label, str(bad))
                continue
            store.numbers[kind] = max(store.numbers[kind], int(ident.rsplit("-", 1)[1]))
            found.setdefault(ident, []).append((entry.name, document, digest))
        for ident in sorted(found, key=lambda i: (int(i.rsplit("-", 1)[1]), i)):
            files = found[ident]
            if len(files) > 1:
                count = "two" if len(files) == 2 else str(len(files))
                store.notes.append(f"duplicate id: {ident} appears in {count} files")
                store.left_out += len(files)
                store.duplicates[kind].add(ident)
                continue
            name, document, digest = files[0]
            if name != f"{ident}.json":
                store.notes.append(f"file name differs from its id: {ident} in {folder}/{_name(name)}")
            store.records[kind][ident] = Record(kind, ident, _fields(store, kind, ident, document), digest,
                                                f"{folder}/{name}")
    return store


def read_body(store, record):
    """(the body text of a document, a note or None). The body is hostile text: read only as a plain file in the documents
    folder, capped, never followed through a link. The note says what is wrong with it: not there, or not the file the hash
    says."""
    name, want = record.fields["body_file"], record.fields["body_sha256"]
    if name is None or store.root is None:
        return None, None
    path = os.path.join(store.root, KINDS["document"][0], name)
    try:
        info = os.lstat(path)
        if not os.path.isfile(path) or os.path.islink(path) or info.st_size > BODY_BYTES * 4:
            return None, "body file is not there"
        with open(path, "rb") as handle:
            raw = handle.read(BODY_BYTES * 4 + 1)
    except OSError:
        return None, "body file is not there"
    import hashlib
    note = None if hashlib.sha256(raw).hexdigest() == want else "stale: the body file differs from its body_sha256"
    return raw[:BODY_BYTES * 4].decode("utf-8", "replace"), note
