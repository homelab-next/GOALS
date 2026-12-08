"""Deliberate breaks of a stored data folder, each of which the independent checker (lint.py) must refuse.

A break is one change made by hand to a COPY of a folder (a record edited, a field added, a file copied): the library never
makes one, a person with an editor can. `apply(root, name)` makes it and returns the codes of the problems the checker is
expected to give (any one of them), or None when the folder has nothing the break needs (it is not counted). The scenarios
run every break that applies and demand the checker's refusal (a hard problem, never only a note).
"""

import json
import os

from . import lint

FOLDERS = {"document": "documents", "objective": "objectives", "line": "lines", "authority": "authorities",
           "decision": "decisions"}
CONTENT = ("document", "objective", "line", "authority")
HASH = ("G06", "G07", "G08", "G09")
ID = ("G01", "G02", "G03", "G04", "G05")


def _records(root, kind):
    base = os.path.join(root, FOLDERS[kind])
    if not os.path.isdir(base):
        return []
    out = []
    for name in sorted(os.listdir(base)):
        if name.endswith(".json"):
            with open(os.path.join(base, name), encoding="utf-8") as handle:
                out.append((os.path.join(base, name), json.load(handle)))
    return out


def _save(path, rec):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(rec, handle, indent=1, sort_keys=True, ensure_ascii=False)


def _first(root, kinds):
    for kind in kinds:
        found = _records(root, kind)
        if found:
            return kind, found[0][0], found[0][1]
    return None


def _seal(kind, rec):
    rec["content_hash"] = lint.content_hash(kind, rec)


def _any(root, change, codes, kinds=CONTENT + ("decision",), reseal=False):
    """Apply `change` to the first record of the first of `kinds` that there is."""
    found = _first(root, kinds)
    if found is None:
        return None
    kind, path, rec = found
    change(rec)
    if reseal and kind in CONTENT:
        _seal(kind, rec)
    _save(path, rec)
    return codes


def _decision(root, change, codes):
    return _any(root, change, codes, kinds=("decision",))


def _cycle(root, kind, key, code):
    found = _records(root, kind)
    if not found:
        return None
    if len(found) >= 2:
        (pa, a), (pb, b) = found[0], found[1]
        a[key], b[key] = b["id"], a["id"]
        for path, rec in ((pa, a), (pb, b)):
            _seal(kind, rec)
            _save(path, rec)
    else:
        path, rec = found[0]
        rec[key] = rec["id"]
        _seal(kind, rec)
        _save(path, rec)
    return (code,)


def _gate_word(root):
    def change(rec):
        if rec["decisions"]:
            rec["decisions"][0]["gate"] = "none"
        else:
            rec["decisions"] = [{"library": "clear", "gate": "none", "scope": "anything"}]
    return _any(root, change, ("G45",), kinds=("authority",), reseal=True)


def _body_changed(root):
    for _, rec in _records(root, "document"):
        if rec.get("body_file"):
            path = os.path.join(root, "documents", rec["body_file"])
            if os.path.isfile(path):
                with open(path, "ab") as handle:
                    handle.write(b"added after storing\n")
                return ("G06",)
    return None


def _text_key(kind):
    return {"document": "title", "objective": "statement", "line": "name", "authority": "role"}[kind]


def _hash_mismatch(root):
    found = _first(root, CONTENT)
    if found is None:
        return None
    kind, path, rec = found
    rec[_text_key(kind)] = str(rec.get(_text_key(kind), "")) + " changed"
    _save(path, rec)
    return HASH


def _wrong_type(root):
    found = _first(root, CONTENT)
    if found is None:
        return None
    kind, path, rec = found
    rec[_text_key(kind)] = 7
    _save(path, rec)
    return ("SCHEMA",)


def _missing_key(root):
    return _any(root, lambda rec: rec.pop("created", None) if "created" in rec else rec.pop("date"), ("SCHEMA",))


def _duplicate_id(root):
    found = _first(root, CONTENT)
    if found is None:
        return None
    kind, path, rec = found
    prefix = rec["id"].split("-")[0]
    _save(os.path.join(os.path.dirname(path), f"{prefix}-9999.json"), rec)
    return ID


BREAKS = {
    "decision-names-a-missing-record": lambda r: _decision(r, lambda d: d.__setitem__("target", "DOC-9999"), ("G12",)),
    "decision-names-the-wrong-kind-of-record": lambda r: _decision(r, lambda d: d.__setitem__("target", d["id"]), ("G12",)),
    "a-stored-state-field": lambda r: _any(r, lambda rec: rec.__setitem__("state", "approved-stated"), ("G10",)),
    "a-stored-trust-field": lambda r: _any(r, lambda rec: rec.__setitem__("trust_status", "reviewed"), ("G10",)),
    "a-stored-stale-field": lambda r: _any(r, lambda rec: rec.__setitem__("stale", False), ("G10",)),
    "a-parent-objective-cycle": lambda r: _cycle(r, "objective", "parent_objective", "REF"),
    "a-replaces-cycle": lambda r: _cycle(r, "document", "replaces", "G36"),
    "a-hash-that-does-not-recompute": _hash_mismatch,
    "a-body-file-changed-after-storing": _body_changed,
    "an-authority-gate-word-other-than-approve-or-two-person": _gate_word,
    "valid-from-after-valid-until": lambda r: _any(
        r, lambda rec: rec.update(valid_from="2027-01-01", valid_until="2026-01-01"), ("G23",), kinds=("authority",),
        reseal=True),
    "a-checked-claim-with-no-catalogue": lambda r: _any(
        r, lambda rec: rec.update(references_checked=True, catalogue=None, item_sha256=None), ("G40",),
        kinds=("authority",)),
    "a-checked-reference-claiming-a-catalogue-it-does-not-match": lambda r: _any(
        r, lambda rec: rec.update(references_checked=True, item_sha256="ab" * 32, defaults=[],
                                  catalogue={"library": "assess", "version": "0.1.0", "content_sha256": "cd" * 32}),
        ("G40",), kinds=("authority",)),
    "an-id-that-is-not-the-file-name": lambda r: _any(r, lambda rec: rec.__setitem__("id", rec["id"][:4] + "9998"), ID),
    "two-files-of-one-id": _duplicate_id,
    "a-schema-that-is-not-the-kinds": lambda r: _any(r, lambda rec: rec.__setitem__("schema", "goals-other/1"), ("SCHEMA",)),
    "a-rejection-with-no-reason": lambda r: _decision(
        r, lambda d: d.update(decision="reject", reason=None), ("G14",)),
    "an-approval-holding-a-reason": lambda r: _decision(r, lambda d: d.update(decision="approve", reason="x"), ("G14",)),
    "a-decision-by-no-one": lambda r: _decision(r, lambda d: d.__setitem__("by", "  "), ("SCHEMA",)),
    "a-decision-hash-that-is-not-a-hash": lambda r: _decision(r, lambda d: d.__setitem__("target_sha256", "zz"), ("SCHEMA",)),
    "more-gap-notes-than-the-cap": lambda r: _any(
        r, lambda rec: rec.__setitem__("gap_notes", [f"note {n}" for n in range(21)]), ("G18",), kinds=CONTENT),
    "a-control-character-in-a-text": lambda r: _any(
        r, lambda rec: rec.__setitem__(_text_key(rec["schema"].split("-")[1].split("/")[0]), "a\x07b"), ("G34",),
        kinds=CONTENT),
    "a-wrong-type-for-a-text": _wrong_type,
    "a-required-key-missing": _missing_key,
}


def names():
    return list(BREAKS)


def apply(root, name):
    """Make the break `name` in the folder `root` (a copy). The codes the checker is expected to give, or None."""
    return BREAKS[name](root)


def refused(root, codes):
    """(whether the checker refuses the folder with one of the codes, its problems)."""
    problems, _ = lint.check_folder(root)
    return any(p.split(" ", 1)[0] in codes for p in problems), problems
