"""The independent checker of a GOALS data folder.

Written from the design (docs/design.md, its invariants G01 to G48, docs/decisions.md and the notes on them) alone. It
imports the standard library only and shares no code with the library it checks: canonical JSON, hashes, the one-line
reading of text, IDs, derived states and gaps are all stated again here.

    check_folder(path, catalogues=(), as_of=None) -> (problems, notes)
    derive_states(path, as_of=None)               -> {id: {"state": s, "flags": [...]}}
    derive_gaps(path, as_of=None)                 -> [{"id", "kind", "gap"}]
    check_answer(document, path, as_of=None)      -> problems
    check_export(document, path, as_of=None)      -> problems     (goals-context/1 and goals-authorities/1)
    python3 -m goalslib.lint --data DIR [--catalogue FILE]... [--as-of D] [--json]

A problem is a break of something the design says plainly. A note is a point the design leaves open, an odd thing that is
not forbidden, or a stale reference: nothing a person must fix. Each line starts with the invariant it concerns (`G06`)
or with `FILE`, `SCHEMA`, `REF`, `NOTE`.
Exit: 0 clean, 1 a problem, 3 only notes, 2 the folder cannot be read.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import tempfile
import unicodedata

# ---- the design's words, stated again -------------------------------------------------------------------------------

LIBRARIES = ("hunt", "clear", "harden", "assess", "strat2task", "path", "case", "learn", "asq", "loadout", "goals",
             "plans", "publish", "detect", "dissect")
LEVELS = ("strategic", "operational", "tactical")
GATES = ("approve", "two-person")
DECISION_WORDS = ("approve", "reject")
STATES = ("draft", "approved-stated", "rejected-stated", "superseded")
FLAGS = ("review-due", "lapsed", "not-yet-valid")
TRUST_WORDS = ("skeleton", "drafted", "reviewed", "tested")
DANGER_CLASSES = ("fetch-and-run", "obscured", "instruction", "weakens-defence", "grants-access", "wipe",
                  "command-shape")
COMPUTED_KEYS = ("state", "trust_status", "stale")
TEXT_CAP = 1000
LIST_CAP = 100
GAP_CAP = 20
SUB_CAP = 50
BODY_CAP = 100001     # 100,000 bytes of content and the one final line feed the stored file ends in (the reconciliation)
FILE_BYTES = 1 << 20
SNAPSHOT_ITEMS_CAP = 20000
STALE_DECISION_NOTE = "stale: the decision was written against a different version of the record"

# kind, folder, id prefix, schema, invariant of its id, invariant of its hash
KINDS = (("document", "documents", "DOC", "goals-document/1", "G01", "G06"),
         ("objective", "objectives", "OBJ", "goals-objective/1", "G02", "G07"),
         ("line", "lines", "LOE", "goals-line/1", "G03", "G08"),
         ("authority", "authorities", "AUT", "goals-authority/1", "G04", "G09"),
         ("decision", "decisions", "DEC", "goals-decision/1", "G05", None))
CONTENT_KINDS = ("document", "objective", "line", "authority")
_COMMON = ("replaces", "defaults", "gap_notes", "created", "content_hash")
FIELDS = {
    "document": ("schema", "id", "level", "title", "issuer", "issued", "review_date", "body_file", "body_sha256") + _COMMON,
    "objective": ("schema", "id", "statement", "level", "parent_document", "parent_objective", "measures") + _COMMON,
    "line": ("schema", "id", "name", "objectives", "end_state") + _COMMON,
    "authority": ("schema", "id", "role", "decisions", "issued_by", "valid_from", "valid_until", "delegable")
                 + _COMMON + ("references_checked", "catalogue", "item_sha256"),
    "decision": ("schema", "id", "target", "target_sha256", "decision", "by", "date", "reason"),
}
OPTIONAL = {"defaults", "gap_notes", "references_checked", "catalogue", "item_sha256"}

GAP = {
    "no_parent": "objective has no parent document", "no_measure": "objective has no measure",
    "no_objective": "document has no objective", "no_issuer_doc": "authority names no issuing document",
    "other_level": "level not in the known list, kept as other", "no_title": "title not stated",
    "no_issuer": "issuer not stated", "no_statement": "statement not stated",
    "no_line_objectives": "line groups no objectives", "no_end_state": "line states no end state",
    "no_role": "authority names no role", "no_scope": "authority names no decision scope",
}
DEFAULT_DELEGABLE = "delegable: false (default)"

HEX64 = re.compile(r"[0-9a-f]{64}\Z")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
TOKEN = re.compile(r"[a-z][a-z0-9]{1,15}\Z")
REFERENCE = re.compile(r"(?<![A-Za-z0-9._:-])([a-z][a-z0-9]{1,15}):([A-Za-z0-9][A-Za-z0-9._:-]{0,99})")
BODY_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}\Z")
LEVEL_GAP = re.compile(r"level (\S+) has no records\Z")
LAPSED_GAP = re.compile(r"authority (\S+) is lapsed \(valid_until (\S+) before as-of (\S+)\)\Z")
REVIEW_GAP = re.compile(r"record (\S+) is review-due \(review_date (\S+) before as-of (\S+)\)\Z")
CONFLICT_GAP = re.compile(r"conflict: (\S+) and (\S+) cover \(library, gate, scope\) with different roles\Z")


class FolderUnreadable(Exception):
    """The data folder itself cannot be read (exit 2)."""


# ---- canonical JSON, hashes, the one-line reading -------------------------------------------------------------------

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def fold_line(text, cap=TEXT_CAP):
    """NFKC; format characters out; white space folded; other control characters and lone surrogates out; folded again;
    cut at the cap."""
    t = unicodedata.normalize("NFKC", text)
    t = "".join(c for c in t if unicodedata.category(c) != "Cf")
    t = " ".join(t.split())
    t = "".join(c for c in t if unicodedata.category(c) not in ("Cc", "Cs"))
    t = " ".join(t.split())
    return t[:cap]


def tok(text):
    """The key a token is matched by: the one-line reading, case folded."""
    return fold_line(text).casefold() if isinstance(text, str) else ""


def _hidden(text):
    return any(unicodedata.category(c) in ("Cc", "Cf", "Cs") for c in text)


def _isint(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _isstr(x):
    return isinstance(x, str)


def _date(x):
    if not (_isstr(x) and DATE.match(x)):
        return False
    try:
        datetime.date.fromisoformat(x)
    except ValueError:
        return False
    return True


def _number(rid):
    m = re.search(r"(\d+)\Z", rid) if _isstr(rid) else None
    return int(m.group(1)) if m else -1


def _asof(as_of):
    if as_of is not None and not _date(as_of):
        raise ValueError("an as-of date is YYYY-MM-DD")
    return as_of


def _list(x):
    return x if isinstance(x, list) else []


def _strs(x):
    return [i for i in _list(x) if _isstr(i)]


# ---- reading the folder ---------------------------------------------------------------------------------------------

class _Report:
    def __init__(self):
        self.problems = set()
        self.notes = set()

    def hard(self, code, where, message):
        self.problems.add(f"{code} {where}: {message}")

    def soft(self, where, message, code="NOTE"):
        self.notes.add(f"{code} {where}: {message}")


def _no_float(text):
    raise ValueError("a floating-point number (design: no float)")


def _no_constant(text):
    raise ValueError("NaN or Infinity (not JSON)")


def _pairs(pairs):
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise ValueError("a key twice: " + fold_line(str(key))[:40])
        seen[key] = value
    return seen


def _load(raw):
    text = raw.decode("utf-8")
    if text.startswith("﻿"):
        text = text[1:]
    return json.loads(text, object_pairs_hook=_pairs, parse_float=_no_float, parse_constant=_no_constant)


class _Folder:
    """The records of a data folder, read as data. `recs[kind]` maps an ID to (file, record), the first file by name."""

    def __init__(self, path, rep=None, view=None):
        self.path = path
        self.view = view     # None: read the folder; else {"folder/NAME": text}: the folder as it would be, read from it
        self.rep = rep or _Report()
        self.recs = {k[0]: {} for k in KINDS}
        self.files = {k[0]: [] for k in KINDS}
        self.bodies = set()
        try:
            if view is None and not os.path.isdir(path):
                raise FolderUnreadable("not a folder")
            if view is None:
                os.listdir(path)
        except OSError as e:
            raise FolderUnreadable(e.__class__.__name__)
        found = False
        for kind, sub, prefix, schema, idcode, _ in KINDS:
            base = os.path.join(path, sub)
            if view is not None:
                names = sorted(p.split("/", 1)[1] for p in view if p.startswith(sub + "/"))
                if not names:
                    continue
            else:
                if os.path.islink(base) or (os.path.exists(base) and not os.path.isdir(base)):
                    self.rep.hard("FILE", sub, "not a folder of records")
                    continue
                if not os.path.isdir(base):
                    continue
                try:
                    names = sorted(os.listdir(base))
                except OSError:
                    raise FolderUnreadable(sub)
            found = True
            for name in names:
                self._file(kind, sub, prefix, schema, idcode, base, name)
        if not found:
            self.rep.soft(".", "no record folder (documents, objectives, lines, authorities, decisions) is there")
        for kind in self.recs:
            for file, rid, rec in self.files[kind]:
                key = rec.get("id") if _isstr(rec.get("id")) else rid
                if key in self.recs[kind]:
                    self.rep.hard(_idcode(kind), file,
                                  f"duplicate id: {key} appears in two files ({self.recs[kind][key][0]})")
                else:
                    self.recs[kind][key] = (file, rec)

    def _file(self, kind, sub, prefix, schema, idcode, base, name):
        file = f"{sub}/{name}"
        full = os.path.join(base, name)
        if kind == "document" and re.match(r"DOC-\d{4,}-body\.md\Z", name):
            self.bodies.add(name)
            return
        if not re.match(rf"{prefix}-\d{{4,}}\.json\Z", name):
            self.rep.soft(file, "a file that is not a record name of this folder, not read")
            return
        if self.view is None and (os.path.islink(full) or not os.path.isfile(full)):
            self.rep.hard("FILE", file, "not a regular file")
            return
        try:
            if self.view is not None:
                raw = self.view[file].encode("utf-8")
                if len(raw) > FILE_BYTES:
                    self.rep.hard("FILE", file, "larger than 1 MiB")
                    return
                rec = _load(raw)
            else:
                if os.path.getsize(full) > FILE_BYTES:
                    self.rep.hard("FILE", file, "larger than 1 MiB")
                    return
                with open(full, "rb") as fh:
                    rec = _load(fh.read())
        except (OSError, ValueError, RecursionError) as e:
            self.rep.hard("FILE", file, "unreadable: " + fold_line(e.__class__.__name__ + " " + str(e))[:120])
            return
        if not isinstance(rec, dict):
            self.rep.hard("FILE", file, "not a JSON object")
            return
        self.files[kind].append((file, name[:-5], rec))
        if rec.get("schema") != schema:
            self.rep.hard("SCHEMA", file, f"schema is not {schema}")
        rid = rec.get("id")
        if rid != name[:-5]:
            self.rep.hard(idcode, file, "id does not match the file name")
        elif not re.match(rf"{prefix}-\d{{4,}}\Z", str(rid)):
            self.rep.hard(idcode, file, "id has the wrong shape")

    def ids(self, kind):
        return sorted(self.recs[kind], key=lambda i: (_number(i), i))

    def get(self, kind, rid):
        hit = self.recs[kind].get(rid) if _isstr(rid) else None
        return hit[1] if hit else None

    def find(self, rid):
        """(kind, record) of any stored document, objective, line or authority by id."""
        for kind in CONTENT_KINDS:
            rec = self.get(kind, rid)
            if rec is not None:
                return kind, rec
        return None, None


def _idcode(kind):
    return next(k[4] for k in KINDS if k[0] == kind)


# ---- hashes ---------------------------------------------------------------------------------------------------------

CONTENT_FIELDS = {
    "document": ("level", "title", "issuer", "issued", "review_date", "body_sha256", "replaces"),
    "objective": ("statement", "level", "parent_document", "parent_objective", "measures", "replaces"),
    "line": ("name", "objectives", "end_state", "replaces"),
    "authority": ("role", "decisions", "issued_by", "valid_from", "valid_until", "delegable", "replaces"),
}


def content_hash(kind, rec):
    """G06 to G09 (the reconciliation's ruling, design 1.1 to 1.4): the SHA-256 of the canonical JSON of the content a person
    gave, the keys of CONTENT_FIELDS and no other: not the id, the date written, the notes, the defaults or the check against a
    snapshot. None when one of those keys is missing (the shape check says so)."""
    if any(k not in rec for k in CONTENT_FIELDS[kind]):
        return None
    return sha({k: rec[k] for k in CONTENT_FIELDS[kind]})


def record_hashes(kind, rec):
    """What a decision binds to (design 1.5, the reconciliation's ruling): ONE value, the SHA-256 of the canonical JSON of
    the whole record over the keys its schema defines (a key added by hand changes nothing). A set of one, so a caller asks
    whether a hash is in it."""
    try:
        return {sha({k: v for k, v in rec.items() if k in FIELDS[kind]})}
    except (ValueError, TypeError, RecursionError):
        return set()


# ---- derived states and gaps ----------------------------------------------------------------------------------------

def _replaced(fold):
    """{replaced id} over every content kind: another stored record of the same kind names it in `replaces`."""
    out = set()
    for kind in CONTENT_KINDS:
        for rid in fold.ids(kind):
            target = fold.get(kind, rid).get("replaces")
            if _isstr(target) and target != rid and target in fold.recs[kind]:
                out.add(target)
    return out


def _decision_key(d, did):
    return (d.get("date") if _date(d.get("date")) else "", _number(did))


def _valid_decisions(fold, kind, rid):
    hashes = record_hashes(kind, fold.get(kind, rid))
    out = []
    for did in fold.ids("decision"):
        d = fold.get("decision", did)
        if d.get("target") == rid and d.get("decision") in DECISION_WORDS and d.get("target_sha256") in hashes:
            out.append(did)
    return out


def _state(fold, kind, rid, replaced):
    if rid in replaced:
        return "superseded"
    valid = _valid_decisions(fold, kind, rid)
    if not valid:
        return "draft"
    win = max(valid, key=lambda d: _decision_key(fold.get("decision", d), d))
    return "approved-stated" if fold.get("decision", win)["decision"] == "approve" else "rejected-stated"


def _flags(kind, rec, as_of):
    out = []
    if as_of is None:
        return out
    if kind == "document" and _date(rec.get("review_date")) and rec["review_date"] < as_of:
        out.append("review-due")
    if kind == "authority":
        if _date(rec.get("valid_until")) and rec["valid_until"] < as_of:
            out.append("lapsed")
        if _date(rec.get("valid_from")) and rec["valid_from"] > as_of:
            out.append("not-yet-valid")
    return out


def _states(fold, as_of):
    replaced = _replaced(fold)
    out = {}
    for kind in CONTENT_KINDS:
        for rid in fold.ids(kind):
            out[rid] = {"state": _state(fold, kind, rid, replaced), "flags": _flags(kind, fold.get(kind, rid), as_of)}
    return out


def derive_states(path, as_of=None):
    """{id: {"state": state, "flags": [review-due, lapsed, not-yet-valid]}} of every document, objective, line and
    authority, derived from the records alone. A folder that cannot be read raises FolderUnreadable."""
    as_of = _asof(as_of)
    return _states(_Folder(path), as_of)


def _scope_key(d):
    return (tok(d.get("library")), tok(d.get("gate")), tok(d.get("scope")))


CONFLICTS_SHOWN = 20


def _gaps(fold, as_of):
    """The gaps of the records present (decisions.md, design 6 as amended by the reconciliation). A record another replaces
    has none, and counts for nothing in another's gap (a document is with an objective through a live objective; a level has
    records through live ones)."""
    out = set()
    replaced = _replaced(fold)
    objs = fold.recs["objective"]
    live = lambda kind: [i for i in fold.ids(kind) if i not in replaced]
    parents = {fold.get("objective", i).get("parent_document") for i in live("objective")}

    def dangling(what, kind, ident, rid, rkind):
        if _isstr(ident) and fold.get(kind, ident) is None:
            out.add((rid, rkind, f"{what} names missing {kind} {ident}"))

    for rid in live("objective"):
        o = fold.get("objective", rid)
        if o.get("parent_document") is None:
            out.add((rid, "objective", GAP["no_parent"]))
        dangling("objective", "document", o.get("parent_document"), rid, "objective")
        dangling("objective", "objective", o.get("parent_objective"), rid, "objective")
        if not _list(o.get("measures")):
            out.add((rid, "objective", GAP["no_measure"]))
    for rid in live("document"):
        if rid not in parents:
            out.add((rid, "document", GAP["no_objective"]))
        d = fold.get("document", rid)
        if as_of and _date(d.get("review_date")) and d["review_date"] < as_of:
            out.add((rid, "document", f"record {rid} is review-due (review_date {d['review_date']} before as-of {as_of})"))
    for rid in live("line"):
        for oid in _strs(fold.get("line", rid).get("objectives")):
            if oid not in objs:
                out.add((rid, "line", f"line names missing objective {oid}"))
    for rid in live("authority"):
        a = fold.get("authority", rid)
        if a.get("issued_by") is None:
            out.add((rid, "authority", GAP["no_issuer_doc"]))
        dangling("authority", "document", a.get("issued_by"), rid, "authority")
        if as_of and _date(a.get("valid_until")) and a["valid_until"] < as_of:
            out.add((rid, "authority", f"authority {rid} is lapsed (valid_until {a['valid_until']} before as-of {as_of})"))
        if as_of and _date(a.get("valid_from")) and a["valid_from"] > as_of:
            out.add((rid, "authority",
                     f"authority {rid} is not yet valid (valid_from {a['valid_from']} after as-of {as_of})"))
    for level in LEVELS:
        held = [fold.get(k, i) for k in ("document", "objective") for i in live(k)]
        if not any(tok(r.get("level")) == level for r in held):
            out.add((None, "level", f"level {level} has no records"))
    # conflicts: authorities that are not replaced and cover one (library, gate, scope) under different roles. Each is
    # named on both, in number order, at most CONFLICTS_SHOWN for one authority (the rest are a cut, counted elsewhere).
    cover = {}
    for rid in live("authority"):
        a = fold.get("authority", rid)
        for d in _list(a.get("decisions")):
            if isinstance(d, dict):
                cover.setdefault(_scope_key(d), {}).setdefault(rid, tok(a.get("role")))
    against = {}
    for roles in cover.values():
        for x in roles:
            for y in roles:
                if x != y and roles[x] != roles[y]:
                    against.setdefault(x, set()).add(y)
    for x, others in against.items():
        for y in sorted(others, key=lambda i: (_number(i), i))[:CONFLICTS_SHOWN]:
            a, b = sorted((x, y), key=lambda i: (_number(i), i))
            out.add((x, "authority", f"conflict: {a} and {b} cover (library, gate, scope) with different roles"))
    return sorted(out, key=lambda t: (t[0] is None, t[0] or "", t[2]))


def derive_gaps(path, as_of=None):
    """Every gap of docs/decisions.md over the records: [{"id", "kind", "gap"}] (id None for a level with nothing in it).
    With as_of the lapsed authorities and the records past their review date are listed too (design section 6)."""
    as_of = _asof(as_of)
    return [{"id": i, "kind": k, "gap": g} for i, k, g in _gaps(_Folder(path), as_of)]


# ---- the checks over records ----------------------------------------------------------------------------------------

def _walk(value, path=""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _walk(v, f"{path}.{k}" if path else str(k))
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from _walk(v, f"{path}[{i}]")
    else:
        yield path, value


def _keys(value):
    if isinstance(value, dict):
        for k, v in value.items():
            yield k
            yield from _keys(v)
    elif isinstance(value, list):
        for v in value:
            yield from _keys(v)


def _generic(rep, file, rec):
    for key in _keys(rec):
        if key in COMPUTED_KEYS:
            rep.hard("G10", file, f"holds a computed field `{key}`")
    for path, value in _walk(rec):
        if _isstr(value):
            if _hidden(value):
                rep.hard("G34", file, f"{path} holds a control or format character (a tab or newline included)")
            else:
                if fold_line(value, 10 ** 9) != value:
                    rep.soft(file, f"{path} is not one folded line (design 9.1)", "G19")
                if value.lower().startswith("[withheld:") or "[withheld:" in value:
                    rep.soft(file, f"{path} imitates a withheld placeholder: it is shown withheld as obscured", "G20")
            if len(value) > TEXT_CAP:
                rep.hard("G19", file, f"{path} is longer than {TEXT_CAP} characters")


def _shape(rep, file, rec, spec):
    """spec: field -> predicate. A missing field or a wrong type is a problem (a missing one only a note when a gap note
    names it); an unknown key is a note."""
    gaps = _strs(rec.get("gap_notes"))
    for field, ok in spec.items():
        if field not in rec:
            if field in OPTIONAL:
                continue
            if any(re.search(rf"(?<![A-Za-z0-9_]){re.escape(field)}(?![A-Za-z0-9_])", n) for n in gaps):
                rep.soft(file, f"`{field}` is missing, and a gap note names it")
            else:
                rep.hard("SCHEMA", file, f"missing key `{field}`")
        elif not ok(rec[field]):
            rep.hard("SCHEMA", file, f"`{field}` has the wrong type or shape")
    for key in rec:
        if key not in spec and key not in COMPUTED_KEYS:
            rep.soft(file, f"unknown key `{key}`: it changes no hash and no state")


def _nullable(pred):
    return lambda x: x is None or pred(x)


def _hex(x):
    return _isstr(x) and bool(HEX64.match(x))


def _liststr(x):
    return isinstance(x, list) and all(_isstr(i) for i in x)


def _bool(x):
    return isinstance(x, bool)


def _caps(rep, file, rec, fields):
    for field, cap, code in fields:
        v = rec.get(field)
        if isinstance(v, list) and len(v) > cap:
            rep.hard(code, file, f"`{field}` holds more than {cap} entries (a cut is counted, never stored over the cap)")


def _expect_gap(rep, file, rec, cond, text):
    notes = _strs(rec.get("gap_notes"))
    if cond and text not in notes and len(notes) < GAP_CAP:
        rep.soft(file, f"expected the gap note: {text}", "G33")
    if not cond and text in notes:
        rep.soft(file, f"gap note says something the record does not show: {text}", "G33")


def _check_common(fold, rep, kind, rid, file, rec, extra_spec):
    _generic(rep, file, rec)
    spec = {"schema": _isstr, "id": _isstr, "replaces": _nullable(_isstr), "created": _date, "content_hash": _hex,
            "defaults": _liststr, "gap_notes": _liststr}
    spec.update(extra_spec)
    _shape(rep, file, rec, spec)
    _caps(rep, file, rec, (("gap_notes", GAP_CAP, "G18"), ("defaults", LIST_CAP, "G37")))
    if _hex(rec.get("content_hash")):
        try:
            want = content_hash(kind, rec)
            if want is not None and want != rec["content_hash"]:
                rep.hard(next(k[5] for k in KINDS if k[0] == kind), file,
                         "content_hash does not recompute from the content fields")
        except (ValueError, TypeError, RecursionError):
            pass
    for row in _strs(rec.get("defaults")):
        if row == DEFAULT_DELEGABLE:
            if kind != "authority" or rec.get("delegable") is not False:
                rep.hard("G33", file, "the defaults row says delegable false, the record does not")
        elif not re.match(r"references: not checked \(no catalogue for [a-z0-9]+\)\Z", row):
            rep.soft(file, "a defaults row in a wording the design does not give", "G33")


def _level(rep, file, rec):
    lv = rec.get("level")
    if _isstr(lv) and lv not in LEVELS and lv != "other":
        rep.soft(file, f"level `{fold_line(lv)[:30]}` is not strategic, operational, tactical or other: the design keeps it as other")
    _expect_gap(rep, file, rec, lv == "other", GAP["other_level"])


def _check_body(fold, rep, file, rid, rec, claimed):
    bf, bsha = rec.get("body_file"), rec.get("body_sha256")
    if bf is None:
        if bsha is not None:
            rep.hard("G06", file, "body_sha256 is set but there is no body file (null when no body file)")
        return
    if not _isstr(bf):
        return
    if not BODY_NAME.match(bf):
        rep.hard("FILE", file, "body_file is not a plain file name of the record's directory")
        return
    if bf != f"{rid}-body.md":
        rep.soft(file, f"body_file is not {rid}-body.md, the name the design's storage table gives")
    if bf in claimed:
        rep.soft(file, f"body_file is also named by {claimed[bf]}")
    claimed.setdefault(bf, rid)
    full = os.path.join(fold.path, "documents", bf)
    if fold.view is not None:
        found = fold.view.get(f"documents/{bf}")
        if found is None:
            rep.hard("FILE", file, f"the body file {bf} is not there as a regular file")
            return
    elif os.path.islink(full) or not os.path.isfile(full):
        rep.hard("FILE", file, f"the body file {bf} is not there as a regular file")
        return
    try:
        if fold.view is not None:
            raw = found.encode("utf-8")
            if len(raw) > BODY_CAP:
                rep.hard("G19", file, f"the body file is larger than 100000 bytes and its final line feed")
                return
        else:
            size = os.path.getsize(full)
            if size > BODY_CAP:
                rep.hard("G19", file, f"the body file is larger than 100000 bytes and its final line feed")
                return
            with open(full, "rb") as fh:
                raw = fh.read(BODY_CAP + 1)
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        rep.hard("FILE", file, "the body file is not readable UTF-8 text")
        return
    if any(c != "\n" and unicodedata.category(c) in ("Cc", "Cf", "Cs") for c in text):
        rep.hard("G34", file, "the body file holds a control or format character other than newline")
    if bsha is None:
        rep.soft(file, "a body file with no body_sha256")
    elif _hex(bsha) and hashlib.sha256(raw).hexdigest() != bsha:
        rep.hard("G06", file, "body_sha256 is not the SHA-256 of the body file's bytes")


def _check_documents(fold, rep):
    claimed = {}
    for rid in fold.ids("document"):
        file, rec = fold.recs["document"][rid]
        _check_common(fold, rep, "document", rid, file, rec, {
            "level": _isstr, "title": _isstr, "issuer": _isstr, "issued": _nullable(_date), "review_date": _nullable(_date),
            "body_file": _nullable(_isstr), "body_sha256": _nullable(_hex)})
        _level(rep, file, rec)
        _expect_gap(rep, file, rec, rec.get("title") == "", GAP["no_title"])
        _expect_gap(rep, file, rec, rec.get("issuer") == "", GAP["no_issuer"])
        if "issued" in rec and rec["issued"] is None and not any(
                "required field missing: issued" == n for n in _strs(rec.get("gap_notes"))):
            rep.soft(file, "issued is null and no gap note says `required field missing: issued`", "G33")
        if _date(rec.get("issued")) and _date(rec.get("review_date")) and rec["review_date"] < rec["issued"]:
            rep.soft(file, "review_date is before the date issued")
        _check_body(fold, rep, file, rid, rec, claimed)
    wanted = {r.get("body_file") for _, r in fold.recs["document"].values()}
    for name in sorted(fold.bodies - wanted):
        rep.soft(f"documents/{name}", "a body file that no document record names")


def _measure_ok(m):
    return isinstance(m, dict) and set(m) == {"name", "target", "observed"} and all(_isstr(v) for v in m.values())


def _check_objectives(fold, rep):
    for rid in fold.ids("objective"):
        file, rec = fold.recs["objective"][rid]
        _check_common(fold, rep, "objective", rid, file, rec, {
            "statement": _isstr, "level": _isstr, "parent_document": _nullable(_isstr),
            "parent_objective": _nullable(_isstr),
            "measures": lambda x: isinstance(x, list) and all(_measure_ok(m) for m in x)})
        _caps(rep, file, rec, (("measures", SUB_CAP, "G37"),))
        _level(rep, file, rec)
        _expect_gap(rep, file, rec, rec.get("statement") == "", GAP["no_statement"])
        if "parent_document" in rec:
            _expect_gap(rep, file, rec, rec["parent_document"] is None, GAP["no_parent"])
        if isinstance(rec.get("measures"), list):
            _expect_gap(rep, file, rec, not rec["measures"], GAP["no_measure"])
        # a parent that is not stored is a GAP (derive_gaps), never a problem; only a cycle is a problem
        seen, cur = {rid}, rec
        while _isstr(cur.get("parent_objective")) and fold.get("objective", cur["parent_objective"]) is not None:
            nxt = cur["parent_objective"]
            if nxt in seen:
                rep.hard("REF", file, "parent_objective makes a cycle")
                break
            seen.add(nxt)
            cur = fold.get("objective", nxt)


def _check_lines(fold, rep):
    for rid in fold.ids("line"):
        file, rec = fold.recs["line"][rid]
        _check_common(fold, rep, "line", rid, file, rec, {"name": _isstr, "objectives": _liststr, "end_state": _isstr})
        _caps(rep, file, rec, (("objectives", SUB_CAP, "G37"),))
        rank = rec.get("rank")      # optional, read by `phase` only: a whole number of 1 or more, 1 the most important; two lines may share one
        if "rank" in rec and not (isinstance(rank, int) and not isinstance(rank, bool) and rank >= 1):
            rep.hard("RANK", file, "`rank` is a whole number of 1 or more (1 the most important): the line is read as stating none")
        _expect_gap(rep, file, rec, rec.get("name") == "", "name not stated")
        _expect_gap(rep, file, rec, rec.get("end_state") == "", GAP["no_end_state"])
        if isinstance(rec.get("objectives"), list):
            _expect_gap(rep, file, rec, not rec["objectives"], GAP["no_line_objectives"])
            if len(set(rec["objectives"])) != len(rec["objectives"]):
                rep.soft(file, "an objective listed twice")
            for oid in _strs(rec["objectives"]):
                if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,99}", oid):
                    rep.soft(file, "an objective entry that is not a plain token")


def _decision_ok(d):
    return isinstance(d, dict) and set(d) == {"library", "gate", "scope"} and all(_isstr(v) for v in d.values())


def _refs_of(rec, extra=()):
    """[(token, id)] of the references in the scopes. A `<token>:<id>` is a reference when the token is a family token or one a
    snapshot was given for (the library's rule, shared with LEARN 4.6): `extra` holds those other tokens (a snapshot's library,
    the library of the record's own `catalogue`)."""
    out = []
    for d in _list(rec.get("decisions")):
        if isinstance(d, dict) and _isstr(d.get("scope")):
            for m in REFERENCE.finditer(d["scope"]):
                t, i = m.group(1), m.group(2)
                if i.endswith("."):
                    i = i[:-1]
                if (t in LIBRARIES or t in extra) and i:
                    out.append((t, i))
    return out


def _snapshots(catalogues, rep):
    out = {}
    for n, c in enumerate(catalogues, 1):
        label = f"catalogue {n}"
        doc = c
        if not isinstance(c, dict):
            try:
                with open(c, "rb") as fh:
                    raw = fh.read(FILE_BYTES + 1)
                if len(raw) > FILE_BYTES:
                    raise ValueError
                doc = _load(raw)
            except (OSError, ValueError, TypeError, RecursionError):
                rep.soft(label, "a snapshot that is not readable: counted as not supplied")
                continue
        if (not isinstance(doc, dict) or doc.get("schema") != "library-catalogue/1" or not _isstr(doc.get("library"))
                or not TOKEN.match(doc["library"]) or not isinstance(doc.get("items"), list)):
            rep.soft(label, "a snapshot that is not a library-catalogue/1 document: counted as not supplied")
            continue
        items = {}
        for it in doc["items"][:SNAPSHOT_ITEMS_CAP]:
            if isinstance(it, dict) and _isstr(it.get("id")):
                items[it["id"]] = it.get("sha256")
        if len(doc["items"]) > SNAPSHOT_ITEMS_CAP:
            rep.soft(label, "a snapshot longer than 20,000 items was cut")
        out.setdefault(doc["library"], {"version": doc.get("version"), "content_sha256": doc.get("content_sha256"),
                                        "items": items})
    return out


def _check_refs(rep, file, rec, snaps):
    checked, cat, item = rec.get("references_checked"), rec.get("catalogue"), rec.get("item_sha256")
    refs = _refs_of(rec, set(snaps) | ({tok(cat["library"])} if isinstance(cat, dict) and _isstr(cat.get("library")) else set()))
    if "references_checked" not in rec:
        if refs:
            rep.soft(file, "the scope holds a reference but references_checked is not stored", "G41")
        if cat is not None or item is not None:
            rep.soft(file, "a catalogue or item_sha256 without references_checked", "G41")
        return
    if not _bool(checked):
        rep.hard("SCHEMA", file, "`references_checked` has the wrong type or shape")
        return
    if "catalogue" in rec and not (cat is None or (isinstance(cat, dict) and set(cat) == {"library", "version", "content_sha256"}
                                                    and all(_isstr(v) for v in cat.values()))):
        rep.hard("SCHEMA", file, "`catalogue` has the wrong type or shape")
        return
    if "item_sha256" in rec and not (item is None or _hex(item)):
        rep.hard("SCHEMA", file, "`item_sha256` has the wrong type or shape")
        return
    rows = _strs(rec.get("defaults")) + _strs(rec.get("gap_notes"))
    explains = any(r.startswith("references: not checked") or re.match(r"names (no item|\d+ items) of the [a-z0-9]+ catalogue", r)
                   for r in rows)
    if checked:
        if not isinstance(cat, dict) or item is None:
            rep.hard("G40", file, "checked, but no catalogue object or no item_sha256")
            return
        token = tok(cat["library"])
        ids = {i for t, i in refs if t == token}
        if not ids:
            rep.hard("G40", file, "checked, but no reference of the scope names the catalogue's library")
        snap = snaps.get(token)
        if snap:
            same = cat.get("content_sha256") == snap["content_sha256"]
            hit = sorted(i for i in ids if i in snap["items"])
            if len(hit) > 1:
                rep.hard("G40", file, "checked, but more than one reference is an item of the snapshot") if same else \
                    rep.soft(file, "stale: the references now match more than one item of the snapshot", "G42")
            elif not hit:
                if same:
                    rep.hard("G40", file, "checked, but no reference is an item of the snapshot it names")
                else:
                    rep.soft(file, f"stale: the item is no longer in the {token} catalogue", "G42")
            elif snap["items"][hit[0]] != item:
                if same:
                    rep.hard("G40", file, "item_sha256 is not the item's sha256 in the snapshot it names")
                else:
                    rep.soft(file, "stale: the item's content has changed since this record was written", "G42")
            elif not same or cat.get("version") != snap["version"]:
                rep.soft(file, "the snapshot supplied is another one than the record was written against", "G42")
    else:
        if item is not None:
            rep.hard("G41", file, "unchecked, but item_sha256 is not null")
        if cat is not None and not explains:
            rep.hard("G41", file, "unchecked, with a catalogue object and no row that says why")
        if refs and cat is None and not explains:
            rep.soft(file, "unchecked references with no defaults row or gap note that says why", "G41")
        for t, _ in refs:
            if t in snaps and cat is None:
                rep.soft(file, f"a snapshot of {t} is supplied but the references are recorded unchecked", "G42")
                break


def _check_authorities(fold, rep, snaps):
    for rid in fold.ids("authority"):
        file, rec = fold.recs["authority"][rid]
        _check_common(fold, rep, "authority", rid, file, rec, {
            "role": _isstr, "decisions": lambda x: isinstance(x, list) and all(_decision_ok(d) for d in x),
            "issued_by": _nullable(_isstr), "valid_from": _nullable(_date), "valid_until": _nullable(_date),
            "delegable": _bool, "references_checked": _bool, "catalogue": lambda x: x is None or isinstance(x, dict),
            "item_sha256": _nullable(_hex)})
        _caps(rep, file, rec, (("decisions", SUB_CAP, "G37"),))
        _expect_gap(rep, file, rec, rec.get("role") == "", GAP["no_role"])
        if isinstance(rec.get("decisions"), list):
            _expect_gap(rep, file, rec, not rec["decisions"], GAP["no_scope"])
        if "issued_by" in rec:
            _expect_gap(rep, file, rec, rec["issued_by"] is None, GAP["no_issuer_doc"])
        for d in _list(rec.get("decisions")):
            if not _decision_ok(d):
                continue
            if d["gate"] not in GATES:
                rep.hard("G45", file, f"gate `{fold_line(d['gate'])[:30]}` is not approve or two-person")
            if not TOKEN.match(d["library"]):
                rep.soft(file, f"library `{fold_line(d['library'])[:30]}` is not a plain lower-case token")
            elif d["library"] not in LIBRARIES:
                rep.soft(file, f"library `{d['library']}` is not one of the family's tokens")
        vf, vu = rec.get("valid_from"), rec.get("valid_until")
        if _date(vf) and _date(vu) and vf > vu:
            rep.hard("G23", file, "valid_from is after valid_until")
        # an issuing document that is not stored is a GAP (derive_gaps), never a problem
        if isinstance(rec.get("decisions"), list):
            _check_refs(rep, file, rec, snaps)


def _check_replaces(fold, rep):
    for kind in CONTENT_KINDS:
        prefix = next(k[2] for k in KINDS if k[0] == kind)
        for rid in fold.ids(kind):
            file, rec = fold.recs[kind][rid]
            target = rec.get("replaces")
            if not _isstr(target):
                continue
            if target == rid:
                rep.hard("G36", file, "replaces itself")
            elif not target.startswith(prefix + "-") and fold.find(target)[0] is not None:
                rep.hard("G36", file, f"replaces {target}, which is a record of another kind")
            elif target not in fold.recs[kind]:
                rep.soft(file, f"replaces {fold_line(target)[:30]}, which is not a stored {kind}", "G36")
            seen, cur = set(), rid
            while True:
                nxt = fold.get(kind, cur).get("replaces") if fold.get(kind, cur) else None
                if not _isstr(nxt) or nxt not in fold.recs[kind] or nxt == cur:
                    break
                if nxt in seen or nxt == rid:
                    rep.hard("G36", file, "replaces makes a cycle")
                    break
                seen.add(nxt)
                cur = nxt
        by = {}
        for rid in fold.ids(kind):
            t = fold.get(kind, rid).get("replaces")
            if _isstr(t) and t != rid:
                by.setdefault(t, []).append(rid)
        for t, ids in by.items():
            if len(ids) > 1:
                rep.soft(f"{kind}s", f"{', '.join(ids)} all replace {t}")


def _check_decisions(fold, rep):
    for did in fold.ids("decision"):
        file, rec = fold.recs["decision"][did]
        _generic(rep, file, rec)
        _shape(rep, file, rec, {"schema": _isstr, "id": _isstr, "target": _isstr, "target_sha256": _hex,
                                "decision": lambda x: _isstr(x) and x in DECISION_WORDS,
                                "by": lambda x: _isstr(x) and bool(x.strip()), "date": _date,
                                "reason": _nullable(_isstr)})
        target = rec.get("target")
        kind, trec = fold.find(target) if _isstr(target) else (None, None)
        if trec is None:
            rep.hard("G12", file, f"names {fold_line(target)[:30] if _isstr(target) else 'no record'}, which is not a stored "
                                  "document, objective, line or authority")
        elif _hex(rec.get("target_sha256")) and rec["target_sha256"] not in record_hashes(kind, trec):
            rep.soft(file, STALE_DECISION_NOTE, "G12")
        if rec.get("decision") == "reject" and not (_isstr(rec.get("reason")) and rec["reason"].strip()):
            rep.hard("G14", file, "a rejection without a reason")
        if rec.get("decision") == "approve" and rec.get("reason") is not None:
            rep.hard("G14", file, "an approval holds a reason (null for approve)")


def check_folder(path, catalogues=(), as_of=None, view=None):
    """Check a data folder: returns (problems, notes), each a sorted list of one-line texts. `catalogues` are
    library-catalogue/1 files (or parsed documents). A folder that cannot be read raises FolderUnreadable. With `view`
    ({"folder/NAME": text} for each file of the folder, a body file too) the folder is read from it instead of from `path`:
    the folder as it would be after a write, checked before anything is written."""
    rep = _Report()
    fold = _Folder(path, rep, view)
    if as_of is not None and not _date(as_of):
        rep.hard("G23", "as-of", "a date argument is YYYY-MM-DD")
    snaps = _snapshots(list(catalogues), rep)
    _check_documents(fold, rep)
    _check_objectives(fold, rep)
    _check_lines(fold, rep)
    _check_authorities(fold, rep, snaps)
    _check_replaces(fold, rep)
    _check_decisions(fold, rep)
    return sorted(rep.problems), sorted(rep.notes)


# ---- the checks over an answer and an export ------------------------------------------------------------------------

_CLOCK = re.compile(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}|\b\d{1,2}:\d{2}:\d{2}\b")
EXPORTS = ("goals-context/1", "goals-authorities/1")
_RECORD_ID = re.compile(r"(DOC|OBJ|LOE|AUT)-\d{4,}\Z")


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


def _dicts(value, skip=()):
    if isinstance(value, dict):
        if value.get("schema") in skip:
            return
        yield value
        for v in value.values():
            yield from _dicts(v, skip)
    elif isinstance(value, list):
        for v in value:
            yield from _dicts(v, skip)


def _parse(document):
    if isinstance(document, (str, bytes)):
        try:
            return json.loads(document, object_pairs_hook=_pairs, parse_constant=_no_constant), None
        except (ValueError, RecursionError) as e:
            return None, f"G29 the document is not JSON: {fold_line(str(e))[:80]}"
    return document, None


def _single_lines(document):
    """The texts of an answer, each of which is one line. The one exception (the reconciliation's ruling): `data.text`, the
    text form of a section, is several lines, so each of its lines is one text."""
    data = document.get("data") if isinstance(document, dict) else None
    for t in _strings({k: v for k, v in document.items() if k != "data"} if isinstance(document, dict) else document):
        yield t
    if isinstance(data, dict):
        for key, value in data.items():
            if key == "text" and _isstr(value):
                yield from value.split("\n")
            else:
                yield from _strings(value)


def _machine_names():
    names = set()
    for n in (os.environ.get("USER"), os.environ.get("LOGNAME"), getattr(os, "uname", lambda: None)() and os.uname().nodename):
        if _isstr(n) and len(n) >= 4:
            names.add(n)
    return names


def _machine_problems(texts, folder):
    out = []
    where = [os.path.abspath(folder), str(folder), os.path.dirname(os.path.abspath(folder)), os.getcwd(),
             os.path.expanduser("~"), tempfile.gettempdir()]
    names = _machine_names()
    for t in texts:
        if _hidden(t):
            out.append("G34 a text holds a control or format character")
        if "Traceback (most recent call last)" in t:
            out.append("G21 a traceback is in the output")
        if any(len(w) > 1 and w in t for w in where):
            out.append("G35 a text names a path")
        if _CLOCK.search(t):
            out.append("G35 a text names a clock time")
        for n in names:
            if re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", t, re.I):
                out.append("G35 a text names the user or the host")
    return out


def _withheld_problems(texts, forms=()):
    """G20: a shown text that holds `[withheld:` is exactly the placeholder of one class of the design, nothing else. A line
    of a text form (`data.text`) holds it after its label (`gap: [withheld: instruction]`), so there each occurrence is whole."""
    out = []
    for t in texts:
        if "[withheld:" in t:
            m = re.fullmatch(r"\[withheld: ([^\]]*)\]", t)
            if not m or m.group(1) not in DANGER_CLASSES:
                out.append("G20 a text imitates or garbles the withheld placeholder")
    for t in forms:
        left = re.sub(r"\[withheld: (?:%s)\]" % "|".join(map(re.escape, DANGER_CLASSES)), "", t)
        if "[withheld:" in left:
            out.append("G20 a line of the text form imitates or garbles the withheld placeholder")
    return out


def _derived_gaps_for(path, as_of):
    fold = _Folder(path)
    return fold, _states(fold, as_of), _gaps(fold, as_of)


NOT_YET_GAP = re.compile(r"authority (\S+) is not yet valid \(valid_from (\S+) after as-of (\S+)\)\Z")


def _timed(gap):
    return bool(LAPSED_GAP.match(gap) or REVIEW_GAP.match(gap) or NOT_YET_GAP.match(gap))


def check_answer(document, path, as_of=None, catalogues=()):
    """Problems in one `library-answer/1` document (a parsed object or its JSON text) against the folder it was made from.
    `catalogues` are the snapshots the command was given (--catalogue): a checked record may be shown `fresh` only when one of
    them is its library's. A folder that cannot be read raises FolderUnreadable."""
    as_of = _asof(as_of)
    snaps = _snapshots(list(catalogues), _Report())
    document, err = _parse(document)
    if err:
        return [err]
    if not isinstance(document, dict):
        return ["G29 the answer is not an object"]
    problems = []
    add = problems.append
    for key, ok in (("schema", lambda x: x == "library-answer/1"), ("library", lambda x: _isstr(x) and bool(x)),
                    ("version", lambda x: _isstr(x) and bool(x)), ("command", lambda x: _isstr(x) and bool(x)),
                    ("ok", _bool), ("private", _bool), ("notes", lambda x: isinstance(x, list) and all(_isstr(i) for i in x)),
                    ("cut", _bool)):
        if key not in document:
            add(f"G29 the envelope lacks `{key}`")
        elif not ok(document[key]):
            add(f"G29 `{key}` has the wrong type or value")
    notes = _strs(document.get("notes"))
    data = document.get("data")
    if document.get("ok") is True:
        if not isinstance(data, dict):
            add("G29 an answer with ok true has no `data` object")
        if "error" in document:
            add("G29 an answer with ok true holds an `error`")
    elif document.get("ok") is False:
        err = document.get("error")
        if not isinstance(err, dict) or not _isstr(err.get("code")) or not _isstr(err.get("message")):
            add("G30 an answer with ok false has no `error` with a code and a message")
        if "data" in document:
            add("G29 an answer with ok false holds `data`")
    more = data.get("more") if isinstance(data, dict) else None
    if document.get("cut") is True and document.get("ok") is True and not (_isint(more) and more >= 1):
        add("G31 cut is true but data.more does not count what was left out")
    if document.get("cut") is False and _isint(more) and more > 0:
        add("G37 data.more counts left-out entries but cut is false")
    if document.get("cut") is False and any(n.lower().startswith("cut:") for n in notes):
        add("G37 a note says something was cut but cut is false")
    fold, states, gaps = _derived_gaps_for(path, as_of)
    shown_data = data if document.get("ok") is True else None
    stated = False
    stale_seen = False
    for d in _dicts(shown_data, skip=EXPORTS):
        did = d.get("id")
        val = d.get("state")
        if _isstr(val):
            if val in ("approved", "rejected"):
                add(f"G13 the reserved word `{val}` is shown as a state (only the -stated words are built)")
            if val in FLAGS:
                add(f"G11 the flag `{val}` is shown as a state: a flag is shown beside the state, never in its place")
            if val.endswith("-stated"):
                stated = True
            if _isstr(did) and did in states:
                if val != states[did]["state"] and val not in ("approved", "rejected"):
                    add(f"G11 {did} is shown as {val}, derived {states[did]['state']}")
            elif _isstr(did) and _RECORD_ID.match(did) and val in STATES:
                add(f"G11 {did} is shown with a state but is not a stored record")
        if _isstr(did) and did in states and isinstance(d.get("flags"), list) and as_of is not None:
            if sorted(x for x in d["flags"] if _isstr(x)) != sorted(states[did]["flags"]):
                add(f"G11 the flags shown for {did} are not the derived ones")
        for key in ("trust_status", "trust"):
            tv = d.get(key)
            word = tv.get("status") if isinstance(tv, dict) else tv
            if _isstr(word) and word in ("reviewed", "tested"):
                add(f"G15 trust is shown as {word}, which no data file can make")
            elif _isstr(word) and key == "trust_status" and word not in TRUST_WORDS:
                add("G15 a trust word that is not one of skeleton, drafted, reviewed, tested")
        if d.get("schema") == "goals-decision/1" or ("target_sha256" in d and _isstr(d.get("target"))):
            stated = True
            kind, trec = fold.find(d["target"]) if _isstr(d.get("target")) else (None, None)
            if trec is not None and d.get("target_sha256") not in record_hashes(kind, trec):
                if not any("stale" in n.lower() for n in notes):
                    add("G27 a decision that does not match its record is shown without a stale note")
        if _isstr(did) and _RECORD_ID.match(did) and str(d.get("schema", "")).startswith("goals-") and did in states:
            kind, trec = fold.find(did)
            if any(fold.get("decision", x).get("target_sha256") not in record_hashes(kind, trec)
                   for x in fold.ids("decision") if fold.get("decision", x).get("target") == did):
                stale_seen = True
        if (isinstance(d.get("record"), dict) and d["record"].get("references_checked") is True) or \
                (d.get("references_checked") is True and "staleness" in d):
            cat = (fold.get("authority", did) or {}).get("catalogue") if _isstr(did) else None
            library = tok(cat.get("library")) if isinstance(cat, dict) else None
            if d.get("staleness") == "fresh":
                if library not in snaps:
                    add("G42 a checked record is shown fresh without a snapshot of its library on the read")
            elif not any("stale" in n.lower() for n in notes):
                add("G42 a checked record is shown without saying whether it is stale or that its staleness is not known")
    if stale_seen and not any("stale" in n.lower() for n in notes):
        add("G27 a record with a stale decision is shown without a stale note")
    if stated and not any("stated" in n for n in notes):
        add('G13 a stated decision is shown without the word "stated" in the notes')
    texts = list(_single_lines(document))
    problems.extend(_machine_problems(texts, path))
    form = shown_data.get("text") if isinstance(shown_data, dict) and _isstr(shown_data.get("text")) else None
    plain = [t for t in _strings(shown_data) if t != form]
    problems.extend(_withheld_problems(plain, form.split("\n") if form else ()))
    # the gaps an answer lists: for a record, the gaps derived from the records present and the gap notes stored on it (each
    # once; a `default: <row>` line is a defaults row). The derived ones are always shown (they are ours, never withheld); a
    # stored one may be shown folded or withheld; nothing else may be shown.
    derived = {}
    for i, _, g in gaps:
        if as_of is None and _timed(g):
            continue
        derived.setdefault(i, set()).add(g)
    shown = {}
    for d in _dicts(shown_data, skip=EXPORTS):
        if _isstr(d.get("id")) and isinstance(d.get("gaps"), list):
            shown.setdefault(d["id"], set()).update(g for g in d["gaps"] if _isstr(g) and not (as_of is None and _timed(g)))
    for rid, got in shown.items():
        if rid not in states:
            continue
        kind, rec = fold.find(rid)
        stored = {fold_line(n) for n in _strs(rec.get("gap_notes"))}
        stored |= {"default: " + fold_line(n) for n in _strs(rec.get("defaults"))}
        want = derived.get(rid, set())
        if not want <= got and document.get("command") in ("get", "list", "gaps"):    # an add names only the gaps of its design row
            add(f"G11 the gaps shown for {rid} lack a derived one: {sorted(want - got)[0]}")
        for g in got - want - stored:
            if not re.fullmatch(r"(default: )?\[withheld: [^\]]*\]", g):
                add(f"G11 the gaps shown for {rid} hold one that is neither derived nor stored: {fold_line(g)[:60]}")
    if document.get("command") == "gaps" and document.get("ok") is True:
        level = {t for t in list(_single_lines({"data": shown_data})) + notes if LEVEL_GAP.match(t)}
        want_level = derived.get(None, set())
        if level != want_level and not (isinstance(more, int) and more > 0):
            add("G11 the levels with nothing in them that the answer lists are not the derived ones")
        if not (isinstance(more, int) and more > 0):
            for rid, g in derived.items():
                if rid is not None and rid not in shown:
                    add(f"G11 the answer lists no gap for {rid}, which has: {sorted(g)[0]}")
    return sorted(set(problems))


def _entries(doc, key):
    v = doc.get(key)
    return [e for e in v if isinstance(e, dict)] if isinstance(v, list) else []


def _same_text(shown, stored):
    if shown == stored:
        return True
    if _isstr(stored) and _isstr(shown):
        m = re.fullmatch(r"\[withheld: ([^\]]*)\]", shown)
        return bool(m and m.group(1) in DANGER_CLASSES) or shown == fold_line(stored)
    return False


def check_export(document, path, as_of=None):
    """Problems in a `goals-context/1` or `goals-authorities/1` export (the document, or a library-answer/1 holding it in
    `data`) against the folder it was made from."""
    as_of = _asof(as_of)
    document, err = _parse(document)
    if err:
        return [err]
    if isinstance(document, dict) and document.get("schema") == "library-answer/1":
        data = document.get("data")
        inner = data if isinstance(data, dict) and data.get("schema") in EXPORTS else None
        if inner is None and isinstance(data, dict):
            inner = next((v for v in data.values() if isinstance(v, dict) and v.get("schema") in EXPORTS), None)
        if inner is None:
            return ["G44 the answer holds no goals-context/1 or goals-authorities/1 document"]
        problems = []
        if any(isinstance(e, dict) and str(e.get("state", "")).endswith("-stated")
               for key in ("documents", "objectives", "lines", "authorities", "lapsed", "unapproved")
               for e in _list(inner.get(key))) and not any("stated" in n for n in _strs(document.get("notes"))):
            problems.append('G13 a stated decision is shown without the word "stated" in the notes')
        return sorted(set(problems + check_export(inner, path, as_of)))
    if not isinstance(document, dict) or document.get("schema") not in EXPORTS:
        return ["G44 the document is not goals-context/1 or goals-authorities/1"]
    fold, states, _ = _derived_gaps_for(path, as_of)
    problems = []
    add = problems.append
    for key in ("library", "version"):
        if not (_isstr(document.get(key)) and document[key]):
            add(f"G29 the export lacks a `{key}` text")
    if not (_date(document.get("generated")) if as_of is not None else document.get("generated") is None):
        add("G23 `generated` is the as-of date given, or null when none was (nothing reads a clock)")
    elif as_of is not None and document.get("generated") != as_of:
        add("G23 `generated` is not the as-of date given")
    if document.get("as_of") != as_of:
        add("G23 `as_of` is not the as-of date given (null when none was)")
    texts = list(_strings(document))
    problems.extend(_machine_problems(texts, path))
    problems.extend(_withheld_problems(texts))
    names = {fold.get("decision", d).get("by") for d in fold.ids("decision")}
    for t in texts:
        for n in names:
            if _isstr(n) and len(n.strip()) >= 3 and re.search(rf"(?<![\w-]){re.escape(n.strip())}(?![\w-])", t, re.I):
                add("G26 a person's name is in the export (roles only)")
    if document["schema"] == "goals-context/1":
        _check_context(document, fold, states, add)
    else:
        _check_authorities_export(document, fold, states, as_of, add)
    return sorted(set(problems))


def _label_of(state):
    return "stated" if state == "approved-stated" else "draft"


def _entry_common(add, rid, e, st):
    """The state, label and flags every exported entry holds (the reconciliation's ruling on design 1.6 and 1.7): the state
    exactly as derived, the label `stated` only for approved-stated and `draft` for any other, the derived flags (none when no
    as-of date was given)."""
    if e["state"] != st["state"]:
        add(f"G11 {rid} is exported as {e['state']}, derived {st['state']}")
    if e["label"] != _label_of(st["state"]):
        add(f"G11 {rid} is labelled {e['label']}: only an approved-stated record is labelled stated")
    if not isinstance(e["flags"], list) or sorted(map(str, e["flags"])) != sorted(st["flags"]):
        add(f"G11 the flags exported for {rid} are not the derived ones")


def _check_context(doc, fold, states, add):
    shapes = {"documents": ("document", {"id", "level", "title", "issuer", "issued", "review_date", "state", "objectives",
                                         "flags", "label"}),
              "objectives": ("objective", {"id", "statement", "level", "parent_document", "parent_objective", "measures",
                                           "state", "flags", "label"}),
              "lines": ("line", {"id", "name", "objectives", "end_state", "state", "flags", "label"})}
    for key, (kind, keys) in shapes.items():
        if not isinstance(doc.get(key), list):
            add(f"G29 the export lacks the list `{key}`")
            continue
        seen = []
        for e in doc[key]:
            if not isinstance(e, dict) or set(e) != keys:
                add(f"G29 an entry of `{key}` does not hold exactly its keys")
                continue
            rid = e["id"]
            seen.append(rid)
            rec = fold.get(kind, rid)
            if rec is None:
                add(f"G11 {rid} is exported but is not a stored {kind}")
                continue
            _entry_common(add, rid, e, states[rid])
            for f in keys - {"id", "state", "objectives", "flags", "label"} | ({"objectives"} if kind == "line" else set()):
                if f == "measures":
                    stored = _list(rec.get(f))
                    if not (isinstance(e[f], list) and len(e[f]) == len(stored) and all(
                            isinstance(g, dict) and isinstance(w, dict) and all(_same_text(g.get(k), w.get(k))
                                                                              for k in ("name", "target", "observed"))
                            for g, w in zip(e[f], stored))):
                        add(f"G11 {rid} exports measures other than the stored ones")
                elif not _same_text(e[f], rec.get(f)):
                    add(f"G11 {rid} exports {f} other than the stored one")
            if kind == "document":
                want = sorted(o for o in fold.ids("objective") if fold.get("objective", o).get("parent_document") == rid)
                if sorted(x for x in _list(e["objectives"]) if _isstr(x)) != want:
                    add(f"G11 {rid} lists objectives other than the ones naming it as parent")
        if sorted(seen) != sorted(fold.ids(kind)):
            add(f"G44 the export's `{key}` does not hold every stored {kind} exactly once")


AUTHORITY_LISTS = ("authorities", "lapsed", "not_yet_valid", "unapproved", "superseded")
AUTHORITY_KEYS = {"id", "role", "decisions", "valid_from", "valid_until", "delegable", "state", "flags", "label",
                  "references_checked", "staleness", "conflicts"}
STALENESS = ("fresh", "stale", "not-known", "not-applicable")


def _expected_lists(st):
    """The lists an authority belongs to (the reconciliation's ruling on design 1.7): `superseded` alone when replaced; else
    `lapsed` and `not_yet_valid` by its flags, `unapproved` when no approve decision wins, and `authorities` (valid) only when
    it is approved-stated and neither lapsed nor not yet valid."""
    if st["state"] == "superseded":
        return {"superseded"}
    out = set()
    if "lapsed" in st["flags"]:
        out.add("lapsed")
    if "not-yet-valid" in st["flags"]:
        out.add("not_yet_valid")
    if st["state"] != "approved-stated":
        out.add("unapproved")
    elif not st["flags"]:
        out.add("authorities")
    return out


def _conflicts_of(fold, rid):
    """The authorities that `rid` conflicts with, in number order, as derived (at most CONFLICTS_SHOWN)."""
    out = []
    for who, _, gap in _gaps(fold, None):
        m = CONFLICT_GAP.match(gap)
        if who == rid and m:
            out.append(m.group(2) if m.group(1) == rid else m.group(1))
    return sorted(out, key=lambda i: (_number(i), i))


def _check_authorities_export(doc, fold, states, as_of, add):
    lib = doc.get("library")
    only = None if lib == "all" or not _isstr(lib) else tok(lib)
    where = {}
    for key in AUTHORITY_LISTS:
        if not isinstance(doc.get(key), list):
            add(f"G29 the export lacks the list `{key}`")
            continue
        for e in doc[key]:
            if not isinstance(e, dict) or set(e) != AUTHORITY_KEYS:
                add(f"G29 an entry of `{key}` does not hold exactly its keys")
                continue
            rid = e["id"]
            rec = fold.get("authority", rid)
            if rec is None:
                add(f"G11 {rid} is exported but is not a stored authority")
                continue
            if key in where.get(rid, set()):
                add(f"G44 {rid} is listed twice in `{key}`")
            where.setdefault(rid, set()).add(key)
            st = states[rid]
            _entry_common(add, rid, e, st)
            if e["staleness"] not in STALENESS:
                add(f"G42 {rid} shows a staleness that is none of {', '.join(STALENESS)}")
            if e["references_checked"] is not rec.get("references_checked", False):
                add(f"G11 {rid} exports references_checked other than the stored one")
            if e["conflicts"] != _conflicts_of(fold, rid):
                add(f"G46 {rid} names conflicts other than the derived ones")
            for f in ("role", "valid_from", "valid_until", "delegable"):
                if not _same_text(e[f], rec.get(f)):
                    add(f"G11 {rid} exports {f} other than the stored one")
            stored = [d for d in _list(rec.get("decisions")) if only is None or (isinstance(d, dict) and tok(d.get("library")) == only)]
            if not isinstance(e["decisions"], list) or len(e["decisions"]) != len(stored):
                add(f"G45 {rid} exports decisions other than the stored ones")
            else:
                for got, was in zip(e["decisions"], stored):
                    if not isinstance(got, dict) or not isinstance(was, dict):
                        continue
                    if got.get("gate") not in GATES:
                        add(f"G45 {rid} exports a gate that is not approve or two-person")
                    elif was.get("gate") == "two-person" and got.get("gate") != "two-person":
                        add(f"G45 {rid} lowers a gate (two-person shown as approve)")
                    elif got.get("gate") != was.get("gate") or not _same_text(got.get("library"), was.get("library")) \
                            or not _same_text(got.get("scope"), was.get("scope")):
                        add(f"G45 {rid} exports a decision entry other than the stored one")
    want = [a for a in fold.ids("authority")
            if only is None or any(isinstance(d, dict) and tok(d.get("library")) == only
                                   for d in _list(fold.get("authority", a).get("decisions")))]
    for rid in want:
        if rid not in where:
            add(f"G44 {rid} is in no list of the export")
        elif where[rid] != _expected_lists(states[rid]):
            add(f"G47 {rid} is listed in {sorted(where[rid])}, it belongs in {sorted(_expected_lists(states[rid]))}")
    for rid in where:
        if rid not in want:
            add(f"G44 {rid} is exported although `--for {fold_line(str(lib))[:20]}` does not select it")
    if as_of is None and (doc.get("lapsed") or doc.get("not_yet_valid")):
        add("G47 authorities are listed as lapsed or not yet valid but no as-of date was given: validity was not checked")


# ---- the command line -----------------------------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m goalslib.lint", add_help=True,
                                     description="Check a GOALS data folder against the design's invariants.")
    parser.add_argument("--data", required=True, metavar="DIR")
    parser.add_argument("--catalogue", action="append", default=[], metavar="FILE")
    parser.add_argument("--as-of", default=None, metavar="D")
    parser.add_argument("--json", action="store_true")
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code in (0, None) else 2
    try:
        problems, notes = check_folder(args.data, args.catalogue, args.as_of)
    except FolderUnreadable as e:
        out = {"ok": False, "error": "the data folder cannot be read: " + str(e), "problems": [], "notes": []}
        print(json.dumps(out, sort_keys=True) if args.json else "cannot read the data folder: " + str(e))
        return 2
    if args.json:
        print(json.dumps({"ok": not problems, "problems": problems, "notes": notes}, sort_keys=True, indent=1))
    else:
        for line in problems:
            print("problem: " + line)
        for line in notes:
            print("note: " + line)
        print(f"{len(problems)} problems, {len(notes)} notes")
    return 1 if problems else (3 if notes else 0)


if __name__ == "__main__":
    sys.exit(main())
