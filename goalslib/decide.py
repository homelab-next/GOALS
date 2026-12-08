"""Decisions (design 1.5, 4, 5): `goals approve` and `goals reject` write a `goals-decision/1` bound to ONE record's hash.

A decision is its own record and a typed name proves nothing: what is written is a CLAIM in a file, so every output that shows it
says `approved-stated` or `rejected-stated` and that it is not an authenticated record. A decision never edits the record. A
decision on a record that was changed afterwards is stale and counts for nothing (the hash no longer matches); deciding again
writes a new decision and the winner rule of design 5.1 (`state.derive`) picks the one that counts. Both refuse a superseded
record, and `reject` refuses a call with no reason. Deciding the same thing again as the same name writes nothing (design
question 5: idempotent). Text (`--by`, `--reason`) is read as one printable line and is screened when shown. Without `--data`
nothing is written. When the private folder has `goals/roles.toml`, `--by` must hold a role that a stored authority lets
approve the record's kind (G26: it only adds caution).
"""

import difflib
import re

from . import answer as view, contract, text, write
from .canon import dumps
from .model import GATES, KINDS, NOTE_CAP, NOTES, RECORD_KINDS, TEXT_CAP

STATED = {"approve": "approved-stated", "reject": "rejected-stated"}
_PLURAL = {"document": "documents", "objective": "objectives", "line": "lines", "authority": "authorities"}


class Refuse(Exception):
    def __init__(self, code, message, problems=(), nearest=(), notes=()):
        super().__init__(message)
        self.code, self.problems, self.nearest, self.notes = code, list(problems), list(nearest), notes


def _line(value, option, required):
    """(the one-line reading, whether it hid something, whether it was cut)."""
    if value is None and option == "--reason":
        raise Refuse("rejected", "--reason holds no text: reject needs a reason, so nothing is written")
    if not isinstance(value, str):
        raise Refuse("bad-input", f"{option} must be a text")
    line, cut = text.one_line(value)
    if required and not line:
        raise Refuse("rejected" if option == "--reason" else "bad-input", f"{option} holds no text")
    return line, text.hides(value), cut


def covers(scope, record):
    """Whether the scope text of a decision entry names the record's kind (`objective`, `objectives`) or the record
    (`OBJ-0001`, `goals:OBJ-0001`)."""
    pieces = {p.strip(".:") for p in re.findall(r"[a-z0-9][a-z0-9._:-]*", text.fold(scope))}
    kind = record.kind
    wanted = {kind, _PLURAL[kind], record.id.lower(), f"goals:{record.id}".lower(), f"goals:{kind}", f"goals:{_PLURAL[kind]}"}
    return bool(pieces & wanted)


def approving_roles(library, record, date):
    """The folded roles of the stored authorities that let approve this record's kind, valid on `date`: an entry of library
    `goals` and a gate word, whose scope names the kind or the record."""
    found = set()
    for authority in library.store.ordered("authority"):
        f = authority.fields
        if authority.id in library.derived.superseded:
            continue
        if (f["valid_until"] and f["valid_until"] < date) or (f["valid_from"] and f["valid_from"] > date):
            continue
        if any(e["library"] == "goals" and e["gate"] in GATES and covers(e["scope"], record) for e in f["decisions"]):
            found.add(text.fold(f["role"]))
    found.discard("")
    return found


def run(library, root, word, ident, by, date, reason, overlay=None):
    """(the answer, the exit code) of approve (word `approve`) or reject (word `reject`). root is the data folder to write to,
    or None: then nothing is written."""
    try:
        return _run(library, root, word, ident, by, date, reason, overlay)
    except Refuse as refusal:
        document = contract.failure(word, refusal.code, str(refusal), problems=refusal.problems,
                                    nearest=refusal.nearest, notes=refusal.notes, private=library.private)
        return document, contract.exit_of(document)


def _run(library, root, word, ident, by, date, reason, overlay=None):
    if not text.is_date(date):
        raise Refuse("bad-input", "date must be a real calendar date written YYYY-MM-DD")
    by_line, by_hid, by_cut = _line(by, "--by", True)
    reason_line, reason_hid, reason_cut = (None, False, False)
    if word == "reject" or reason is not None:
        reason_line, reason_hid, reason_cut = _line(reason, "--reason", word == "reject")
    store, derived = library.store, library.derived
    target = store.find(ident) if isinstance(ident, str) else None
    if target is None:
        if isinstance(ident, str) and any(ident in found for found in store.duplicates.values()):
            raise Refuse("rejected", f"{ident} is in more than one file, so no decision is written until a person removes one")
        near = difflib.get_close_matches(ident if isinstance(ident, str) else "", [i for i in store.ids()], n=3, cutoff=0.5)
        raise Refuse("unknown-id", f"unknown ID {text.safe_id(ident)}"
                     + (f"; nearest valid {'ID' if len(near) == 1 else 'IDs'}: {', '.join(near)}" if near else ""), nearest=near)
    if target.kind not in RECORD_KINDS:
        raise Refuse("bad-input", f"{target.id} is a decision: only a document, objective, line or authority is approved or rejected")
    if root is not None and store.duplicates["decision"]:
        raise Refuse("rejected", "two files hold one decision ID: nothing is stored until a person removes one of them")
    if target.id in derived.superseded:
        raise Refuse("rejected", f"{target.id} is replaced by {', '.join(derived.replaced_by[target.id])}: a decision on it "
                     "counts for nothing, so none is written; decide the one that replaces it")
    notes = []
    if overlay is not None and overlay.roles is not None:
        held = overlay.roles_of(by_line, by_hid) & approving_roles(library, target, date)
        if not held:
            # the private folder says who holds which role: a name that holds none that a stored authority lets approve
            # this kind is refused. It only adds caution (G26).
            raise Refuse("rejected", f"--by holds no role that a stored authority lets approve a {target.kind}, so no decision "
                         "is written (the private folder's roles list says who holds which role)")
        notes.append("--by holds a role the private folder lists and a stored authority lets approve this kind; it is still a "
                     "claim written in a file, not an authenticated record")
    best = derived.winner.get(target.id)
    if best is not None and best.fields["decision"] == word and text.fold(best.fields["by"]) == text.fold(by_line):
        data = {"written": False, "id": best.id, "target": target.id, "target_sha256": target.sha256, "decision": word,
                "word": STATED[word], "counts": True, "target_state": STATED[word], "date": best.fields["date"],
                "stated": True, "already": True}
        data["text"] = (f"{best.id} already counts: {STATED[word]} for {target.id} by the same name: nothing written; this "
                        "decision is a claim written in a file, not an authenticated record")
        notes = [NOTES["stated"], f"{best.id} already says {STATED[word]} for {target.id} by the same name: nothing was written "
                 "(a decision made again by the same name is not written twice)"] + notes
        document = contract.answer(word, data, notes=notes + library.folder_notes(), private=library.private)
        return document, contract.exit_of(document, library.incomplete())
    shown = view.Shown()
    record = {"schema": KINDS["decision"][1], "id": None, "target": target.id, "target_sha256": target.sha256,
              "decision": word, "by": by_line, "date": date, "reason": reason_line if word == "reject" else None}
    number, written, folder = store.numbers["decision"], False, None
    while True:
        number += 1
        record["id"] = f"DEC-{number:04d}"
        if root is None:
            break
        try:
            if folder is None:
                write.guard(root, [(KINDS["decision"][0], f"{record['id']}.json", dumps(record))])
                folder = write.folder(root, KINDS["decision"][0])
            write.once(folder, f"{record['id']}.json", dumps(record))
            written = True
            break
        except FileExistsError:
            continue
        except write.Refused as refused:
            raise Refuse("rejected", "the checker refuses what would be stored, so nothing was stored",
                         problems=refused.problems[:20]) from None
        except (OSError, write.FolderError):
            raise Refuse("rejected", f"{record['id']} could not be written; nothing was stored") from None
    counts = best is None or (date, number) > (best.fields["date"], best.number)
    state = STATED[word] if counts else derived.state[target.id]
    notes.insert(0, NOTES["stated"])
    if best is not None:
        if counts:
            notes.append(f"{best.id} ({STATED[best.fields['decision']]}) was written before: this later decision counts instead, "
                         "by the later date (equal dates: the higher number)")
        else:
            notes.append(f"{best.id} ({STATED[best.fields['decision']]}) has a later date and still counts: this decision is "
                         "outweighed")
    for label, hid in (("--by", by_hid), ("--reason", reason_hid)):
        if hid:
            notes.append(f"{label}: invisible or control characters were removed")
    cut = by_cut or reason_cut
    if by_cut:
        notes.append(f"cut: --by is longer than {TEXT_CAP} characters")
    if reason_cut:
        notes.append(f"cut: --reason is longer than {TEXT_CAP} characters")
    if root is None:
        notes.append("nothing was stored: no --data folder was given; the ID shown is the one it would take")
    data = {"written": written, "id": record["id"], "target": target.id, "target_sha256": target.sha256, "decision": word,
            "word": STATED[word], "counts": counts, "target_state": state,
            "by": shown.line(by, f"by of {record['id']}"), "date": date,
            "reason": None if reason_line is None else shown.line(reason, f"reason of {record['id']}"), "stated": True,
            "already": False}
    verb = "written" if written else "would be written"
    data["text"] = (f"{record['id']} {verb}: {STATED[word]} for {target.id}: this decision is a claim written in a file, "
                    f"not an authenticated record\nstate: {state}")
    notes = list(dict.fromkeys(notes + shown.notes + library.folder_notes()))
    if len(notes) > NOTE_CAP:
        notes = notes[:NOTE_CAP] + [f"and {len(notes) - NOTE_CAP} more notes"]
    document = contract.answer(word, data, notes=notes, cut=cut, private=library.private)
    return document, contract.exit_of(document, library.incomplete() or cut)
