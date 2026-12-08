"""Hand-built stored records for the tests: valid ones with the hashes that recompute, and a way to put them in a folder.
Tests that need a record the library never writes (a stale decision, a duplicate ID, a stored `state`) make it here."""

from pathlib import Path

from goalslib import store
from goalslib.canon import dumps, sha256
from goalslib.model import CONTENT_FIELDS, KINDS


def hashed(kind, record):
    """The record with its content_hash made from its content fields."""
    record = dict(record)
    record["content_hash"] = sha256({key: record[key] for key in CONTENT_FIELDS[kind]})
    return record


def whole(kind, record):
    """The hash a decision binds to: the keys the schema defines (store.known_keys)."""
    return sha256({key: record[key] for key in store.known_keys(kind) if key in record})


def document(n=1, **over):
    base = {"schema": "goals-document/1", "id": f"DOC-{n:04d}", "level": "strategic", "title": f"Document {n}",
            "issuer": "Chief Officer", "issued": "2026-01-05", "review_date": None, "body_file": None, "body_sha256": None,
            "replaces": None, "defaults": [], "gap_notes": [], "created": "2026-01-10"}
    return hashed("document", {**base, **over})


def objective(n=1, **over):
    base = {"schema": "goals-objective/1", "id": f"OBJ-{n:04d}", "statement": f"Objective {n}", "level": "strategic",
            "parent_document": "DOC-0001", "parent_objective": None,
            "measures": [{"name": "m", "target": "t", "observed": "o"}], "replaces": None, "defaults": [], "gap_notes": [],
            "created": "2026-01-10"}
    return hashed("objective", {**base, **over})


def line(n=1, **over):
    base = {"schema": "goals-line/1", "id": f"LOE-{n:04d}", "name": f"Line {n}", "objectives": ["OBJ-0001"],
            "end_state": "Done.", "replaces": None, "defaults": [], "gap_notes": [], "created": "2026-01-10"}
    return hashed("line", {**base, **over})


def authority(n=1, **over):
    base = {"schema": "goals-authority/1", "id": f"AUT-{n:04d}", "role": f"Role {n}",
            "decisions": [{"library": "clear", "gate": "approve", "scope": "scenario approval"}], "issued_by": "DOC-0001",
            "valid_from": None, "valid_until": None, "delegable": False, "replaces": None, "references_checked": False,
            "catalogue": None, "item_sha256": None, "defaults": [], "gap_notes": [], "created": "2026-01-10"}
    return hashed("authority", {**base, **over})


MAKERS = {"document": document, "objective": objective, "line": line, "authority": authority}


def decision(n, target, word="approve", date="2026-02-01", by="Reviewer One", reason=None, sha=None):
    """A decision bound to the hash of `target` (a record dict made here), unless `sha` is given."""
    kind = next(k for k, (_, schema, _) in KINDS.items() if schema == target["schema"])
    return {"schema": "goals-decision/1", "id": f"DEC-{n:04d}", "target": target["id"],
            "target_sha256": sha or whole(kind, target), "decision": word, "by": by, "date": date,
            "reason": reason if word == "reject" and reason is None or reason else (None if word == "approve" else "No.")}


def put(root, record):
    """Write a record under root in the folder of its kind, as the library writes it."""
    kind = next(k for k, (_, schema, _) in KINDS.items() if schema == record["schema"])
    path = Path(root) / KINDS[kind][0] / f"{record['id']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps(record), encoding="utf-8")
    return path
