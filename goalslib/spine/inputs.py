"""What may be handed in (17.4): sort each input into its kind, hash it, and give a module what it needs to use it.

`classify` names the kind of a path. `read_all` reads a set of paths as hostile input and never raises for a bad one: it lists
it as unused, with the reason. `built_from` gives the rows of the data block. A proposal is matched to a line of the owner's
text by file name and the line's own text; the hash and the line number are only hints. Not handed in is not taken back.
"""

import json
import os
import tomllib
from pathlib import Path

from . import phasedoc, registry as registry_module
from .canon import plain, sha256, sha256_bytes
from .text import norm

LIMITS = phasedoc.SIZE_LIMITS                 # 17.4: the size limit of each kind of input
MAX_BYTES = LIMITS["phase-document"]
MAX_MEMBERS = 1000
MAX_RECORD = LIMITS["record"]
KINDS = ("document", "record", "folder", "catalogue", "answer", "text", "unused")
ROW_KIND = {"document": "phase-document", "unused": "unusable"}   # the names of 17.4 in `built_from`
RECORD_KINDS = ("record", "document", "catalogue", "answer")
CATALOGUE = "library-catalogue/1"
ANSWER = "library-answer/1"


class Input:
    """One input as read: its name (no folder path), kind, hash, and what it holds."""

    def __init__(self, name, kind, sha=None, value=None, text=None, members=None, why=None, fault=False, children=(),
                 edited_text=False):
        self.name, self.kind, self.sha256, self.value, self.text = name, kind, sha, value, text
        self.files = []                    # a folder: [relative name, file hash] of every file (E4, 5.1)
        self.rel = name                    # E4: a member of a folder is named by its path relative to the folder, `/` between the parts
        self.members, self.why, self.fault, self.children, self.edited_text = members, why, fault, list(children), edited_text

    def row(self):
        row = {"name": self.name, "kind": ROW_KIND.get(self.kind, self.kind), "sha256": self.sha256}
        if self.kind == "folder":
            row["members"] = self.members
        if self.is_view():
            row["view_of"] = self.value["view_of"]              # A8: a module handed a view names what it is a view of
        return row

    def is_view(self):
        """Whether this is a phase document that is a view (A8): it carries `view_of`. A view is read, never `revised_from`."""
        return self.kind == "document" and isinstance(self.value, dict) and "view_of" in self.value

    def lines(self):
        return source_lines(self.text) if self.kind == "text" else []


def line_id(line):
    """The ID of a line of the owner's text: its own text, folded, hashed. An edit elsewhere in the file does not move it."""
    return "ln-" + sha256_bytes(norm(line).encode("utf-8"))[:12]


def lesson_id(record_hash):
    """The lesson ID of a phase-issue/1 (17.12): `iss-` and the first 12 hex digits of the SHA-256 of `iss:` and the record's hash,
    so that the ID is not itself a prefix of a hash."""
    return "iss-" + sha256_bytes(("iss:" + record_hash).encode("utf-8"))[:12]


def source_lines(text):
    """The owner's text as numbered source lines: [(number from 1, the line)], blank lines left out."""
    return [(n, line.strip()) for n, line in enumerate(text.split("\n"), 1) if line.strip()]


def _unused(name, why, sha=None):
    return Input(name, "unused", sha=sha, why=why, fault=True)


def row_ids(record, registry=None):
    """The IDs of the rows a record holds that may be cited (17.4, A4, C2): for each list the registry names for the record's schema
    (`eval-ledger/1`: the lists `row` and `objective`), the text of each row's ID key; where a row has a `key` the ID is `<row>#<key>`
    (a correction repeats a `row` with a new `key`). A record whose schema the registry gives no citable list holds none."""
    registry = registry or registry_module.default()
    found = set()
    if not isinstance(record, dict):
        return found
    for list_key, id_key in registry.citable(record.get("schema")):
        rows = record.get(list_key)
        for row in rows if isinstance(rows, list) else []:
            ident = row.get(id_key) if isinstance(row, dict) else None
            if isinstance(ident, str):
                key = row.get("key")
                found.add(f"{ident}#{key}" if isinstance(key, str) and key else ident)
    return found


def _encodable(value):
    """Whether every text in a value (keys too) can be encoded as UTF-8: no lone surrogate."""
    if isinstance(value, str):
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            return False
        return True
    if isinstance(value, dict):
        return all(_encodable(k) and _encodable(v) for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return all(_encodable(v) for v in value)
    return True


def _from_value(name, raw, value, registry=None):
    registry = registry or registry_module.default()
    schema = value.get("schema") if isinstance(value, dict) else None
    if not _encodable(value):
        return _unused(name, "its text cannot be encoded as UTF-8 (a lone surrogate)", sha256_bytes(raw))
    if not isinstance(schema, str):
        return _unused(name, "a record with no schema", sha256_bytes(raw))
    if schema == phasedoc.SCHEMA:
        return _unused(name, "a phase document is a Markdown file", sha256_bytes(raw))
    if schema == CATALOGUE:
        return Input(name, "catalogue", sha256(value), value)
    if schema == ANSWER:
        return Input(name, "answer", sha256(value), value)
    if schema in registry.schemas():
        return Input(name, "record", sha256(value), value)
    return _unused(name, "the schema is not one the registry lists", sha256_bytes(raw))


def read_file(path, registry=None):
    path = Path(path)
    name = path.name
    suffix = path.suffix.lower()
    cap = LIMITS["catalogue"] if suffix in (".json", ".toml") else LIMITS["phase-document"]      # the most any file of its suffix may be
    try:
        if path.stat().st_size > cap:
            return _unused(name, f"too large (the limit is {cap} bytes)")
        raw = path.read_bytes()
    except OSError:
        return _unused(name, "cannot be read")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return _unused(name, "not text", sha256_bytes(raw))
    if "\x00" in text:
        return _unused(name, "not text", sha256_bytes(raw))
    if suffix in (".json", ".toml"):
        try:
            if suffix == ".json":
                value = phasedoc.loads(text)
            else:
                if phasedoc.depth_of(text) > phasedoc.MAX_DEPTH:
                    raise ValueError("deep")
                value = plain(tomllib.loads(text))
        except (ValueError, RecursionError):
            return _unused(name, "cannot be read as " + suffix[1:].upper(), sha256_bytes(raw))
        found = _from_value(name, raw, plain(value), registry)
        if len(raw) > MAX_RECORD and found.kind != "catalogue":
            return _unused(name, f"too large for a record (the limit is {MAX_RECORD} bytes)", sha256_bytes(raw))
        return found
    full, data, faults, _ = phasedoc.read(raw)               # bytes, never a text: a one-line text is not a file name (D3)
    if data is not None:
        if data.get("sha256") != phasedoc.data_hash(data):
            return _unused(name, "a phase document whose data was edited by hand", sha256_bytes(raw))
        found = Input(name, "document", data["sha256"], data)
        if phasedoc.edited(full, data):
            found.edited_text = True
        return found
    if any(not f.startswith("no block labelled") for f in faults):
        return _unused(name, "a phase document whose data block cannot be used", sha256_bytes(raw))
    if len(raw) > LIMITS["text"]:
        return _unused(name, f"too large for a text (the limit is {LIMITS['text']} bytes)", sha256_bytes(raw))
    return Input(name, "text", sha256_bytes(raw), text=text)


MAX_DEPTH = 4                                 # E4: a folder is read to this many levels (a file directly in it is level 1)


def _skipped(name):
    """A name a version-control or editor tool leaves: it starts with `.`, or it is a `__pycache__` folder. Skipped, not counted (17.4, E4)."""
    return name.startswith(".") or name == "__pycache__"


def _walk(path):
    """([relative names with `/`, sorted], the number of files deeper than MAX_DEPTH) of the regular files under a folder. Links are neither read
    nor entered; names that a tool leaves are skipped."""
    found, deep = [], 0
    stack = [(path, "", 1)]
    while stack:
        here, prefix, level = stack.pop()
        try:
            names = sorted(os.listdir(here))
        except OSError:
            continue
        for name in names:
            full = here / name
            if _skipped(name) or full.is_symlink():
                continue
            if full.is_dir():
                if level < MAX_DEPTH:
                    stack.append((full, prefix + name + "/", level + 1))
                else:
                    deep += sum(1 for _, dirs, files in os.walk(full) for f in files if not _skipped(f) and not any(_skipped(d) for d in dirs))
            elif full.is_file():
                found.append(prefix + name)
    return sorted(found), deep


def read_folder(path, registry=None):
    """A folder is EVERY REGULAR FILE under it (17.4, E4, 5.1): to depth 4, at most 1000, links not followed, each named by its path relative to
    the folder with `/`. A file's hash is its canonical-JSON hash where it is a family record or document, else the SHA-256 of its bytes; the
    folder's is that of the sorted list of [relative name, file hash]; `members` counts all the files. A file that is not a family record is no
    fault; one that could not be read at all (too large, unreadable) is."""
    path = Path(path)
    if not os.access(path, os.R_OK | os.X_OK):
        return _unused(path.name, "cannot be read")
    names, deep = _walk(path)
    cut = len(names) > MAX_MEMBERS or deep > 0
    children, files, bad = [], [], 0
    for member in names[:MAX_MEMBERS]:
        child = read_file(path / member, registry)
        child.rel = member
        if child.kind == "unused" and (child.sha256 is None or child.why == "cannot be read" or child.why.startswith("too large")):
            bad += 1
            continue
        files.append([member, child.sha256])
        if child.kind in RECORD_KINDS:
            children.append(child)
    found = Input(path.name, "folder", sha256(sorted(files)), members=len(files), children=children)
    found.files = sorted(files)
    found.why = []
    if cut:
        found.why.append(f"cut: only the first {MAX_MEMBERS} files, to {MAX_DEPTH} levels deep, were read")
        found.fault = True
    if bad:
        found.why.append(f"{bad} files could not be read at all")
        found.fault = True
    return found


def read_input(path, registry=None):
    path = Path(path)
    if path.is_dir():
        return read_folder(path, registry)
    if path.is_file():
        return read_file(path, registry)
    return _unused(path.name or "input", "does not exist")


def classify(path):
    """The kind of what is at a path: document, record, folder, catalogue, answer, text, or unused (17.4)."""
    return read_input(path).kind


def missing(paths):
    """The paths that do not exist: a bad argument for the command (exit 2), never a gap."""
    return [str(p) for p in paths if not os.path.exists(p)]


class Loaded:
    """A set of inputs, read, de-duplicated and put in a fixed order (so that the order handed in changes nothing)."""

    def __init__(self, items, registry=None):
        self.registry = registry
        seen, out = set(), []
        for item in sorted(items, key=lambda i: (i.name, i.sha256 or "", i.kind)):
            key = (item.name, item.sha256, item.kind)
            if key not in seen:
                seen.add(key)
                out.append(item)
        self.items = out

    def _all(self):
        for item in self.items:
            yield item
            yield from item.children

    def usable(self):
        return [i for i in self.items if i.kind != "unused"]

    def hashes(self):
        return {i.sha256 for i in self._all() if i.sha256} | {h for i in self.items for _, h in i.files if h}

    def documents(self):
        """{data hash: data} of every phase document handed in, those in a folder too."""
        return {i.sha256: i.value for i in self._all() if i.kind == "document"}

    def documents_of(self, token, registry=None, exclude=()):
        """The documents of one module (a token or its alias), newest by made_at first: [(Input, data)]. `exclude`: data hashes left out,
        the documents the module incorporates (D10): an incorporated plan is read and used and is never `revised_from`."""
        registry = registry or self.registry or registry_module.default()
        mine = registry.find(token)
        found = [(i, i.value) for i in self._all() if i.kind == "document" and not i.is_view()
                 and registry.find(i.value.get("library")) is mine and i.sha256 not in exclude]
        return sorted(found, key=lambda pair: (pair[1].get("made_at") or "", pair[0].sha256), reverse=True)

    def records(self, schema):
        """[(Input, record)] of the records of one schema, those in a folder too."""
        return [(i, i.value) for i in self._all() if i.kind == "record" and i.value.get("schema") == schema]

    def texts(self):
        return [i for i in self.items if i.kind == "text"]

    def line_ids(self):
        return {i.sha256: {line_id(line) for _, line in i.lines()} for i in self._all() if i.kind == "text"}

    def blob(self):
        """All the text that was handed in, for the check that a path or a time in a document was given, not made up."""
        parts = []
        for i in self._all():
            if i.kind == "text":
                parts.append(i.text)
            elif i.value is not None:
                parts.append(json.dumps(i.value, ensure_ascii=False))
        return "\n".join(parts)

    def built_from(self):
        return [i.row() for i in self.items if i.sha256]

    def unused(self):
        """The `unused` rows for what could not be used: {name, why, fault}. fault is true where 17.2 says exit 3: an input that
        cannot be read, a cut at a limit, an edit of the text by hand."""
        rows = []
        for i in self._all():
            if i.kind == "unused":
                rows.append({"name": i.rel, "why": i.why, "fault": True})
            elif i.kind == "folder":
                rows += [{"name": i.name, "why": why, "fault": True}
                         for why in i.why]
            if i.edited_text:
                rows.append({"name": i.rel, "why": "its text was edited by hand: the data was used, the text was not",
                             "fault": True})
        return rows

    def ids_by_hash(self):
        """{hash: the IDs the input holds}: the items of a document, the line IDs of a text, the IDs of a catalogue's items, the
        `id` of a record (a phase-issue/1 has `iss-` and 12 hex digits of its hash), and for a folder those of its members."""
        found = {}
        for i in self._all():
            if not i.sha256:
                continue
            ids = set()
            if i.kind == "document":
                ids = {x.get("id") for x in i.value.get("items", []) if isinstance(x.get("id"), str)}
            elif i.kind == "text":
                ids = {line_id(line) for _, line in i.lines()}
            elif i.kind == "catalogue":
                ids = {x.get("id") for x in i.value.get("items", []) if isinstance(x, dict) and isinstance(x.get("id"), str)}
            elif i.kind in ("record", "answer"):
                ids = {i.value["id"]} if isinstance(i.value.get("id"), str) else set()
                ids |= row_ids(i.value, self.registry)
                if i.value.get("schema") == "phase-issue/1":
                    ids.add(lesson_id(i.sha256))
            elif i.kind == "folder":
                for child in i.children:
                    ids |= self._ids_of_child(child, self.registry)
            found.setdefault(i.sha256, set()).update(ids)
        return found

    @staticmethod
    def _ids_of_child(child, registry=None):
        if child.kind == "document":
            return {x.get("id") for x in child.value.get("items", []) if isinstance(x.get("id"), str)}
        if child.kind == "catalogue":
            return {x.get("id") for x in child.value.get("items", []) if isinstance(x, dict) and isinstance(x.get("id"), str)}
        ids = {child.value["id"]} if isinstance(child.value, dict) and isinstance(child.value.get("id"), str) else set()
        ids |= row_ids(child.value, registry)
        if isinstance(child.value, dict) and child.value.get("schema") == "phase-issue/1":
            ids.add(lesson_id(child.sha256))
        return ids

    def recheck(self, old, item):
        """Whether an item of the earlier document `old` still holds (17.4, 'not handed in is not taken back'):
        `holds`, `gone` (every input it rested on was handed in again and no longer holds it), `not-handed-in` (an input it
        rested on was not handed in again: the item is kept and the gap says it could not be re-checked), or `unrooted`."""
        rests = item.get("rests_on", [])
        if not rests:
            return "unrooted"
        names = {r.get("sha256"): r.get("name") for r in old.get("built_from", [])}
        verdicts = []
        for rest in rests:
            now = [i for i in self.items if i.name == names.get(rest.get("input")) and i.kind != "unused"]
            if not now:
                verdicts.append("not-handed-in")
            elif any(i.sha256 == rest.get("input") for i in now):
                verdicts.append("holds")
            elif any(self._holds(i, rest.get("id")) for i in now):
                verdicts.append("holds")
            else:
                verdicts.append("gone")
        if "holds" in verdicts:
            return "holds"
        return "not-handed-in" if "not-handed-in" in verdicts else "gone"

    @staticmethod
    def _holds(item, ident):
        if item.kind == "text":
            return any(line_id(line) == ident for _, line in item.lines())
        if item.kind == "document":
            return ident in {i.get("id") for i in item.value.get("items", [])}
        return True


def read_all(paths, registry=None):
    """Every path read; one that is bad is unused with its reason, never an exception. `registry`: the registry whose schemas make a
    record (default: the packaged one); the set keeps it for `documents_of`."""
    return Loaded([read_input(p, registry) for p in paths], registry)


def built_from(paths, registry=None):
    """The rows of `built_from` for some paths: name (no folder path), kind, sha256, the members of a folder, `view_of` of a view."""
    return read_all(paths, registry).built_from()


# ---------------------------------------------------------------- a proposal and the line it is about

class Match:
    def __init__(self, state, number=None, ident=None, source=None, hints=()):
        self.state, self.number, self.id, self.source, self.hints = state, number, ident, source, tuple(hints)


def match_proposal(proposal, loaded):
    """Match a `phase-proposal/1` to a line of the owner's text: by the file's NAME and the line's OWN TEXT. The file's hash and the
    line number are hints that break a tie between two lines alike. An edit elsewhere in the file does not orphan it.
    state: `found`; `file-not-handed-in` (nothing is taken back); `line-gone` (the file is handed in and no line says it)."""
    source = proposal.get("source") if isinstance(proposal, dict) else None
    if not isinstance(source, dict) or not isinstance(source.get("file"), str) or not isinstance(source.get("text"), str):
        return Match("unreadable")
    files = [i for i in loaded.texts() if i.name == source["file"]]
    if not files:
        return Match("file-not-handed-in")
    want = norm(source["text"])
    hits = [(i, n, line) for i in files for n, line in i.lines() if norm(line) == want]
    if not hits:
        return Match("line-gone")
    hint = source.get("line")
    best = next((h for h in hits if h[1] == hint), None) or next((h for h in hits if h[0].sha256 == source.get("sha256")), hits[0])
    kept = []
    if best[1] == hint:
        kept.append("line")
    if best[0].sha256 == source.get("sha256"):
        kept.append("hash")
    return Match("found", best[1], line_id(best[2]), best[0], kept)
