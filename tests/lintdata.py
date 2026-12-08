"""A clean data folder built by hand from the design, for the checker's tests. It calls no goalslib module: the hashes and
the folding are stated again here, so it and the checker are two readings of the design.

`records()` returns {"documents": {id: record}, ...}; `write(folder, records)` stores them (and the body file) as the
design's paths say; `snapshot()` is a library-catalogue/1 document for the checked authority; `tmp(test)` is the ONE way
a test makes a temporary folder.

What the clean folder holds, with --as-of 2026-12-08:
  states   draft, approved-stated, rejected-stated, superseded (a winner by later date, by higher DEC number, a record
           superseded that has a decision)
  flags    review-due (DOC-0001), lapsed (AUT-0002), not-yet-valid (AUT-0003)
  gaps     one of each of the design's section 6, see GAPS
"""
import copy
import hashlib
import json
import os

AS_OF = "2026-12-08"


def tmp(test):
    """The suite's one helper (tests.support.tmp) as a path text: a unique folder, removed by its exact path at cleanup."""
    from .support import tmp as made
    return str(made(test))


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha(value):
    return hashlib.sha256(canon(value).encode("utf-8")).hexdigest()


CONTENT = {
    "goals-document/1": ("level", "title", "issuer", "issued", "review_date", "body_sha256", "replaces"),
    "goals-objective/1": ("statement", "level", "parent_document", "parent_objective", "measures", "replaces"),
    "goals-line/1": ("name", "objectives", "end_state", "replaces"),
    "goals-authority/1": ("role", "decisions", "issued_by", "valid_from", "valid_until", "delegable", "replaces"),
}


def seal(rec):
    """The content hash: the canonical JSON of the content fields the design lists for the record's kind (design 1.1 to 1.4:
    what a person gave; not the id, the date written, the notes or the check against a snapshot)."""
    rec["content_hash"] = sha({k: rec[k] for k in CONTENT[rec["schema"]] if k in rec})
    return rec


BODY = b"Direction for the year.\nA second line of the body.\n"
BODY_NAME = "DOC-0001-body.md"


def document(n, level, title, issuer, issued, *, review=None, body=False, replaces=None, gaps=(), defaults=()):
    return seal({"schema": "goals-document/1", "id": f"DOC-{n:04d}", "level": level, "title": title, "issuer": issuer,
                 "issued": issued, "review_date": review, "body_file": BODY_NAME if body else None,
                 "body_sha256": hashlib.sha256(BODY).hexdigest() if body else None, "replaces": replaces,
                 "defaults": list(defaults), "gap_notes": list(gaps), "created": "2026-01-05"})


def objective(n, statement, level, *, doc=None, parent=None, measures=(), replaces=None, gaps=(), defaults=()):
    return seal({"schema": "goals-objective/1", "id": f"OBJ-{n:04d}", "statement": statement, "level": level,
                 "parent_document": doc, "parent_objective": parent,
                 "measures": [{"name": m, "target": "a target", "observed": "how it is seen"} for m in measures],
                 "replaces": replaces, "defaults": list(defaults), "gap_notes": list(gaps), "created": "2026-01-06"})


def line(n, name, objectives, end_state, *, replaces=None, gaps=(), defaults=()):
    return seal({"schema": "goals-line/1", "id": f"LOE-{n:04d}", "name": name, "objectives": list(objectives),
                 "end_state": end_state, "replaces": replaces, "defaults": list(defaults), "gap_notes": list(gaps),
                 "created": "2026-01-07"})


def authority(n, role, decisions, *, issued_by="DOC-0001", valid_from=None, valid_until=None, delegable=False,
              replaces=None, gaps=(), defaults=(), refs=None):
    rec = {"schema": "goals-authority/1", "id": f"AUT-{n:04d}", "role": role,
           "decisions": [{"library": a, "gate": b, "scope": c} for a, b, c in decisions], "issued_by": issued_by,
           "valid_from": valid_from, "valid_until": valid_until, "delegable": delegable, "replaces": replaces,
           "defaults": list(defaults), "gap_notes": list(gaps), "created": "2026-01-08"}
    if refs is not None:
        rec.update(refs)
    return seal(rec)


def decision(n, target, word, *, by="J. Rivera", date="2026-02-01", reason=None):
    return {"schema": "goals-decision/1", "id": f"DEC-{n:04d}", "target": target["id"], "target_sha256": sha(target),
            "decision": word, "by": by, "date": date, "reason": reason}


def snapshot(item_sha=None):
    return {"schema": "library-catalogue/1", "library": "hunt", "version": "0.1.0", "content_sha256": sha("hunt snapshot"),
            "vocab": {}, "items": [{"id": "T1003.001", "kind": "technique", "title": "LSASS", "sections": [], "status": None,
                                    "sha256": item_sha or sha("item T1003.001")},
                                   {"id": "T1053.005", "kind": "technique", "title": "Tasks", "sections": [], "status": None,
                                    "sha256": sha("item T1053.005")}]}


# the gaps and flags the clean folder shows with AS_OF
GAPS = [
    {"id": "AUT-0001", "kind": "authority",
     "gap": "conflict: AUT-0001 and AUT-0005 cover (library, gate, scope) with different roles"},
    {"id": "AUT-0002", "kind": "authority",
     "gap": "authority AUT-0002 is lapsed (valid_until 2026-06-30 before as-of 2026-12-08)"},
    {"id": "AUT-0003", "kind": "authority",
     "gap": "authority AUT-0003 is not yet valid (valid_from 2027-01-01 after as-of 2026-12-08)"},
    {"id": "AUT-0004", "kind": "authority", "gap": "authority names no issuing document"},
    {"id": "AUT-0005", "kind": "authority",
     "gap": "conflict: AUT-0001 and AUT-0005 cover (library, gate, scope) with different roles"},
    {"id": "DOC-0001", "kind": "document",
     "gap": "record DOC-0001 is review-due (review_date 2026-06-01 before as-of 2026-12-08)"},
    {"id": "DOC-0002", "kind": "document", "gap": "document has no objective"},
    {"id": "LOE-0002", "kind": "line", "gap": "line names missing objective OBJ-0009"},
    {"id": "OBJ-0003", "kind": "objective", "gap": "objective has no parent document"},
    {"id": None, "kind": "level", "gap": "level tactical has no records"},
]
STATES = {
    "DOC-0001": ("approved-stated", ["review-due"]), "DOC-0002": ("rejected-stated", []), "DOC-0003": ("superseded", []),
    "DOC-0004": ("draft", []),
    "OBJ-0001": ("approved-stated", []), "OBJ-0002": ("rejected-stated", []), "OBJ-0003": ("draft", []),
    "OBJ-0004": ("superseded", []), "OBJ-0005": ("draft", []),
    "LOE-0001": ("approved-stated", []), "LOE-0002": ("draft", []),
    "AUT-0001": ("approved-stated", []), "AUT-0002": ("approved-stated", ["lapsed"]),
    "AUT-0003": ("approved-stated", ["not-yet-valid"]), "AUT-0004": ("draft", []), "AUT-0005": ("draft", []),
}


def records():
    snap = snapshot()
    cat = {"library": "hunt", "version": "0.1.0", "content_sha256": snap["content_sha256"]}
    docs = [
        document(1, "strategic", "Direction of the year", "Board", "2025-01-10", review="2026-06-01", body=True),
        document(2, "operational", "Handling of alerts", "Head of operations", "2025-03-01"),
        document(3, "strategic", "Earlier direction", "Board", "2024-01-10"),
        document(4, "strategic", "Direction of the next year", "Board", "2026-07-01", replaces="DOC-0003"),
    ]
    objs = [
        objective(1, "Know every system that holds client data", "strategic", doc="DOC-0001", measures=["share of systems listed"]),
        objective(2, "Review alert handling each quarter", "operational", doc="DOC-0001", parent="OBJ-0001",
                  measures=["reviews done", "reviews planned"]),
        objective(3, "Keep a list of owners", "operational", parent="OBJ-0001", measures=["owners named"],
                  gaps=["objective has no parent document"]),
        objective(4, "Earlier aim", "strategic", doc="DOC-0003", gaps=["objective has no measure"]),
        objective(5, "Later aim", "strategic", doc="DOC-0004", measures=["aim met"], replaces="OBJ-0004"),
    ]
    lines = [
        line(1, "Visibility", ["OBJ-0001", "OBJ-0002"], "Every system is listed and watched."),
        line(2, "Ownership", ["OBJ-0003", "OBJ-0009"], "Every system has an owner."),
    ]
    refs = {"references_checked": True, "catalogue": cat, "item_sha256": snap["items"][0]["sha256"]}
    auts = [
        authority(1, "Chief of security", [("clear", "approve", "containment of a host"),
                                           ("hunt", "two-person", "hunt:T1003.001")],
                  valid_from="2025-06-01", defaults=[DEFAULT_DELEGABLE], refs=refs),
        authority(2, "Deputy chief", [("assess", "approve", "sign-off of audit results")], valid_from="2025-01-01",
                  valid_until="2026-06-30", defaults=[DEFAULT_DELEGABLE]),
        authority(3, "Incoming chief", [("harden", "two-person", "baseline changes")], valid_from="2027-01-01",
                  defaults=[DEFAULT_DELEGABLE]),
        authority(4, "Head of IT", [("harden", "two-person", "clear:CLR-0001 changes")], issued_by=None, delegable=True,
                  gaps=["authority names no issuing document"],
                  defaults=["references: not checked (no catalogue for clear)"],
                  refs={"references_checked": False, "catalogue": None, "item_sha256": None}),
        authority(5, "Head of operations", [("clear", "approve", "containment of a host")], defaults=[DEFAULT_DELEGABLE]),
    ]
    by_id = {r["id"]: r for r in docs + objs + lines + auts}
    decs = [
        decision(1, by_id["DOC-0001"], "approve", date="2026-02-01"),
        decision(2, by_id["DOC-0002"], "reject", date="2026-02-02", reason="Not what the board meant."),
        decision(3, by_id["OBJ-0002"], "approve", date="2026-03-01"),
        decision(4, by_id["OBJ-0002"], "reject", date="2026-03-01", reason="Too broad."),
        decision(5, by_id["OBJ-0001"], "approve", date="2026-05-01"),
        decision(6, by_id["OBJ-0001"], "reject", date="2026-04-01", reason="Too early."),
        decision(7, by_id["LOE-0001"], "approve", date="2026-02-10"),
        decision(8, by_id["AUT-0001"], "approve", date="2026-02-11"),
        decision(9, by_id["AUT-0002"], "approve", date="2026-02-12"),
        decision(10, by_id["AUT-0003"], "approve", date="2026-02-13"),
        decision(11, by_id["DOC-0003"], "approve", date="2026-02-14"),
    ]
    return {"documents": {r["id"]: r for r in docs}, "objectives": {r["id"]: r for r in objs},
            "lines": {r["id"]: r for r in lines}, "authorities": {r["id"]: r for r in auts},
            "decisions": {r["id"]: r for r in decs}}


DEFAULT_DELEGABLE = "delegable: false (default)"


def write(folder, recs, body=BODY):
    for sub, items in recs.items():
        os.makedirs(os.path.join(folder, sub), exist_ok=True)
        for rid, rec in items.items():
            with open(os.path.join(folder, sub, rid + ".json"), "w", encoding="utf-8") as fh:
                json.dump(rec, fh, indent=1, sort_keys=True, ensure_ascii=False)
    if body is not None and "documents" in recs:
        with open(os.path.join(folder, "documents", BODY_NAME), "wb") as fh:
            fh.write(body)


def clean(folder):
    recs = records()
    write(folder, recs)
    return recs


def write_snapshot(path, doc=None):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc or snapshot(), fh, sort_keys=True)


def mutated(recs, sub, rid, change):
    """A deep copy of the records with `change(record)` applied to one of them."""
    out = copy.deepcopy(recs)
    change(out[sub][rid])
    return out


def reseal(rec):
    """Recompute a content hash after a change that should leave the hash valid (to test the other rule alone)."""
    return seal(rec)
