"""The two exports (design 7): `goals-context/1` for Strat2Task and `goals-authorities/1`. Both are printed and never written
into another library or the overlay: a person or the host places the file. Each is the `data` of a `library-answer/1`.

Nothing is decided here. Only a record whose state is `approved-stated` is labelled `stated` (and that is a claim written in a
file); every other is labelled `draft` beside its exact state. An authority is listed as valid only when it is approved-stated,
not replaced and, with an --as-of date, inside its window; lapsed, not-yet-valid, unapproved and replaced ones are listed apart,
never as valid. Two authorities that cover one (library, gate, scope) with different roles are named as a conflict, never
resolved. An authority only adds caution: nothing here lowers a gate a library states.
"""

from . import answer as view, contract, snapshot, text
from .model import CONFLICTS_SHOWN, GAP, LEVELS, NOTES
from .serve import Refusal, _token

STATED_WORDS = ("approved-stated", "rejected-stated")


def _label(state):
    return "stated" if state == "approved-stated" else "draft"


def _level_key(record):
    level = record.fields["level"]
    return (LEVELS.index(level) if level in LEVELS else len(LEVELS), record.number)


def context(library, target):
    """(the answer, whether it is served incomplete) for `goals export --for TOKEN`."""
    if text.fold(target or "") != "strat2task":
        raise Refusal("bad-input", "the only export built is --for strat2task")
    derived, store, shown = library.derived, library.store, view.Shown()
    documents, objectives, lines = [], [], []
    children = {}
    for o in store.ordered("objective"):
        children.setdefault(o.fields["parent_document"], []).append(o.id)
    for record in sorted(store.records["document"].values(), key=_level_key):
        f, label = record.fields, f"{record.id}"
        state = derived.state[record.id]
        documents.append({
            "id": record.id, "level": f["level"], "title": shown.line(f["title"], f"title of {label}"),
            "issuer": shown.line(f["issuer"], f"issuer of {label}"), "issued": f["issued"], "review_date": f["review_date"],
            "state": state, "flags": derived.flags(record), "label": _label(state),
            "objectives": children.get(record.id, [])})
    for record in store.ordered("objective"):
        f, label = record.fields, record.id
        state = derived.state[record.id]
        objectives.append({
            "id": record.id, "statement": shown.line(f["statement"], f"statement of {label}"), "level": f["level"],
            "parent_document": f["parent_document"], "parent_objective": f["parent_objective"],
            "measures": [{k: shown.line(row[k], f"a measure of {label}") for k in ("name", "target", "observed")}
                         for row in f["measures"][:view.LIST_CAP]],
            "state": state, "flags": [], "label": _label(state)})
    for record in store.ordered("line"):
        f, label = record.fields, record.id
        state = derived.state[record.id]
        lines.append({"id": record.id, "name": shown.line(f["name"], f"name of {label}"),
                      "objectives": list(f["objectives"][:view.LIST_CAP]),
                      "end_state": shown.line(f["end_state"], f"end_state of {label}"), "state": state, "flags": [],
                      "label": _label(state)})
    document = {"schema": "goals-context/1", "library": text.fold(target), "version": _version(), "generated": library.as_of,
                "as_of": library.as_of, "documents": documents, "objectives": objectives, "lines": lines}
    notes = library.folder_notes() + shown.notes
    if any(r["state"] in STATED_WORDS for r in documents + objectives + lines):
        notes.append(NOTES["stated"])
    notes += [] if library.as_of is not None else [NOTES["no_as_of"]]
    return contract.answer("export", document, notes=list(dict.fromkeys(notes)), private=library.private), \
        library.incomplete()


def _version():
    from . import __version__
    return __version__


def _entry(library, record, only, snaps):
    f, derived = record.fields, library.derived
    state = derived.state[record.id]
    shown = view.Shown()
    label = record.id
    entries = [e for e in f["decisions"] if only is None or e["library"] == only]
    word, _ = snaps.staleness(f)
    row = {"id": record.id, "role": shown.line(f["role"], f"role of {label}"),
           "decisions": [{"library": shown.line(e["library"], f"a decision entry of {label}", 100), "gate": e["gate"],
                          "scope": shown.line(e["scope"], f"a decision entry of {label}")} for e in entries[:view.LIST_CAP]],
           "valid_from": f["valid_from"], "valid_until": f["valid_until"], "delegable": f["delegable"], "state": state,
           "flags": derived.flags(record), "label": _label(state), "references_checked": f["references_checked"],
           "staleness": word, "conflicts": derived.conflicts_of(record.id)[:CONFLICTS_SHOWN]}
    return row, shown.notes


def authorities(library, token, snaps):
    """(the answer, whether it is served incomplete) for `goals authorities [--for TOKEN]`."""
    only = None if token is None else text.fold(_token(token, "for"))
    derived, store = library.derived, library.store
    valid, lapsed, not_yet, unapproved, replaced, notes = [], [], [], [], [], []
    stale = False
    for record in store.ordered("authority"):
        f = record.fields
        if only is not None and not any(e["library"] == only for e in f["decisions"]):
            continue
        row, more = _entry(library, record, only, snaps)
        notes += more
        state, flags = row["state"], row["flags"]
        if row["staleness"] == "stale":
            stale = True
            notes.append(f"{record.id}: {snaps.staleness(f)[1]}")
        if state == "superseded":
            replaced.append(row)
            continue
        if "lapsed" in flags:
            lapsed.append(row)
            notes.append(GAP["lapsed"].format(a=record.id, d=f["valid_until"], e=library.as_of))
        if "not-yet-valid" in flags:
            not_yet.append(row)
            notes.append(GAP["not_yet"].format(a=record.id, d=f["valid_from"], e=library.as_of))
        if state != "approved-stated":
            unapproved.append(row)
        elif not flags:
            valid.append(row)
        for other in row["conflicts"]:
            a, b = sorted((record.id, other))
            notes.append(GAP["conflict"].format(a=a, b=b))
        if len(derived.conflicts_of(record.id)) > CONFLICTS_SHOWN:
            notes.append(f"cut: {record.id} conflicts with {len(derived.conflicts_of(record.id))} authorities; {CONFLICTS_SHOWN} are shown")
    document = {"schema": "goals-authorities/1", "library": only or "all", "version": _version(),
                "generated": library.as_of, "as_of": library.as_of, "validity_checked": library.as_of is not None,
                "authorities": valid, "lapsed": lapsed, "not_yet_valid": not_yet, "unapproved": unapproved,
                "superseded": replaced}
    if any(r["state"] in STATED_WORDS for r in valid + lapsed + not_yet + unapproved):
        notes.append(NOTES["stated"])
    if library.as_of is None:
        notes.append(NOTES["no_validity"])
    if any(r["staleness"] == "not-known" for r in valid + lapsed + not_yet + unapproved):
        notes.append(snapshot.NOT_KNOWN)
    notes = library.folder_notes() + snaps.notes + list(dict.fromkeys(notes))
    return contract.answer("authorities", document, notes=notes, private=library.private), \
        stale or snaps.problem or library.incomplete()
