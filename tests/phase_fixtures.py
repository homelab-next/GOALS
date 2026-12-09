"""Invented inputs for `goals phase`. Nothing here is real: roles, not persons; generic invented work.

The upstream document is Strat2Task's own shipped example, copied byte for byte into `goalslib/data/phase-examples/upstream`
(a test holds it equal to Strat2Task's where that repository sits beside this one). The owner's lines and authorities are
written in GOALS's record schema (`goals-line/1` with the optional keys `takes_in` and `period`; `goals-authority/1`). The
degraded inputs are the owner's lines as plain text with two proposals, one taken by a person and one not. The LEARN-shaped
document is made with the vendored spine, as LEARN would make it (LEARN is built apart from this library). Used by the make
script of the shipped examples and by the tests.
"""

import json
import os
import re
from pathlib import Path

from goalslib.spine import phasedoc
from . import records

REPO = Path(__file__).resolve().parent.parent
BASE = REPO / "goalslib" / "data" / "phase-examples"
UP1, UP2 = BASE / "upstream" / "S2T_20261210T090000Z.md", BASE / "upstream" / "S2T_20261217T090000Z.md"
TD, T1, T2 = "2026-12-11T09:00:00Z", "2026-12-12T09:00:00Z", "2026-12-18T09:00:00Z"
CASE = "C-EXAMPLE"
REVISION = 6          # the revision of part 17 the vendored spine follows
# HUB (read only): a checkout beside this repository, or the one GOALS_HUB names. Its checker and its kit are held against this
# library whenever HUB sits beside: a HUB at another revision of part 17 makes them fail (and `test_spine` says so), never skip.
HUB = Path(os.environ.get("GOALS_HUB") or REPO.parent / "HUB")


def hub_revision():
    """The revision of part 17 HUB's code follows (None where HUB is not there)."""
    try:
        found = re.search(r"^REVISION = (\d+)", (HUB / "hublib" / "phasedoc.py").read_text(encoding="utf-8"), re.M)
    except OSError:
        return None
    return int(found.group(1)) if found else None


HUB_SAME_REVISION = hub_revision() is not None and (HUB / "hublib" / "lint.py").is_file()       # HUB is beside (the name is kept)
PERIOD = "the first quarter of 2027"


def write(folder, name, value):
    path = Path(folder) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    text = value if isinstance(value, str) else json.dumps(value, indent=1, sort_keys=True) + "\n"
    path.write_bytes(text.encode("utf-8", "surrogatepass"))          # a hostile test text may hold a lone surrogate: the file then is not text
    return path


def line_record(n, name, takes_in, end_state, period=None, **more):
    """A stored `goals-line/1` record as GOALS writes it (the hash recomputes), with the optional keys `takes_in` and `period`
    that only `phase` reads (the checker notes them as unknown keys: they change no hash and no state)."""
    rec = records.line(n, name=name, objectives=[], end_state=end_state, takes_in=takes_in, gap_notes=["line groups no objectives"], **more)
    if period is not None:
        rec["period"] = period
    return rec


def authority_record(n, role, decisions, valid_from="2026-01-05", valid_until="2027-12-31", **more):
    return records.authority(n, role=role, decisions=[{"library": lib, "gate": gate, "scope": scope} for lib, gate, scope in decisions],
                             issued_by=None, valid_from=valid_from, valid_until=valid_until,
                             gap_notes=["authority names no issuing document"], **more)


def lines(folder):
    """The owner's two lines of effort, in GOALS's record schema: the first takes in an objective (and so its effects), the
    second one effect."""
    folder = Path(folder) / "lines"
    write(folder, "LOE-0001.json", line_record(1, "Detect and respond", ["O-01"],
                                               "A persistence mechanism on a workstation is found within a day."))
    write(folder, "LOE-0002.json", line_record(2, "Reduce the attack surface", ["E-02"],
                                               "A standard account cannot read the credential store."))
    return folder


def authorities(folder):
    folder = Path(folder) / "authorities"
    write(folder, "AUT-0001.json", authority_record(1, "Security Programme Director", [("goals", "approve", "goals and lines of effort for a period")]))
    write(folder, "AUT-0002.json", authority_record(2, "Head of Incident Response", [("goals", "approve", "work on line LOE-0001"),
                                                                                      ("clear", "approve", "scenario approval")]))
    return folder


def owner_text(folder):
    """The owner's lines as plain text, and two proposals: the first taken by a person, the second not."""
    folder = Path(folder)
    text = write(folder / "owner", "lines.txt", "Find and remove persistence on workstations.\n"
                                                "Keep standard accounts away from the credential store.\n")
    out = [text]
    for n, (said, taken) in enumerate((("Find and remove persistence on workstations.", "person:a.rivera"),
                                       ("Keep standard accounts away from the credential store.", None)), 1):
        body = ["schema = \"phase-proposal/1\"", f'id = "prop-line-{n}"', 'by = "model:drafter"']
        if taken:
            body.append(f'taken_by = "{taken}"')
        body += ["", "[source]", 'file = "lines.txt"', f'text = "{said}"', "", "[becomes]", 'library = "goals"', 'kind = "line"',
                 f'id = "LOE-{n:04d}"', f'text = "{said}"']
        out.append(write(folder / "owner", f"proposal-{n}.toml", "\n".join(body) + "\n"))
    return out


def learn_document(folder, goal, made_at="2026-12-16T09:00:00Z", before_revision_4=False, asks="change"):
    """A LEARN-shaped phase document with one lesson addressed to goals (it names a goal), one to another module. The module an item is
    addressed to is its key `for` (revision 4); `before_revision_4` makes the document as it was before, with a shown label `For`."""
    def addressed(token):
        if before_revision_4:
            return {"shown": [{"label": "For", "text": token}]}
        return {"for_": token, "asks": asks} if asks else {"for_": token}
    items = [phasedoc.new_item("PRP-0001", "proposal", f"Reword {goal} so that it says which workstation groups it covers.", carried=True,
                               **addressed("goals")),
             phasedoc.new_item("PRP-0002", "proposal", "Add the second approver to the weekly check.", carried=True, **addressed("plans"))]
    data = {"library": "learn", "version": "0.1.0", "case": CASE, "made_at": made_at, "headline": "Two proposals; one is for goals.",
            "built_from": [], "revised_from": None, "items": items, "assumptions": [], "gaps": [], "changes": [], "proposed": [],
            "asked": [], "answers": [], "read": [], "unused": [], "suggested_timing": []}
    prepared, _ = phasedoc.prepare(data)
    path = Path(folder) / "LEARN_20261216T090000Z.md"
    path.write_text(phasedoc.render(prepared), encoding="utf-8")
    return path


def decision(folder, item, sha, word="reject", reason="The owner moved this goal to a later period.", name="decision.toml",
             ident="dec-drop-goal", by="person:a.rivera", made_at="2026-12-17T10:00:00Z", proposal=None):
    body = ["schema = \"phase-decision/1\"", f'id = "{ident}"', f'decision = "{word}"', f'by = "{by}"', f'made_at = "{made_at}"']
    if reason:
        body.append(f'reason = "{reason}"')
    body += ["", "[about]", 'library = "goals"', f'item = "{item}"', f'item_sha256 = "{sha}"']
    if proposal:
        body.append(f'proposal = "{proposal}"')
    return write(folder, name, "\n".join(body) + "\n")


def outcome(folder, goal, sha, measure, value, name="outcome.toml", ident="out-weekly-check", made_at="2026-12-15T10:00:00Z"):
    """A `phase-outcome/1` about a goal that records the value of its measure (a whole number)."""
    body = ['schema = "phase-outcome/1"', f'id = "{ident}"', 'result = "partly"', 'what = "The weekly check was made once."',
            'by = "person:a.rivera"', f'made_at = "{made_at}"', "", "[item]", 'library = "goals"', f'id = "{goal}"', f'sha256 = "{sha}"', "",
            "[[values]]", f'measure = "{measure}"', f"value = {value}", 'how = "the weekly check"']
    return write(folder, name, "\n".join(body) + "\n")


def ledger(folder, item, score="partly", name="ledger.toml", row=None, key=None):
    """An EVAL ledger (`eval-ledger/1`) with one scored row about `item` (a measure ID or a goal's ID)."""
    body = ['schema = "eval-ledger/1"', 'guide = "' + "0" * 64 + '"', "", "[[row]]", f'row = "{row or "ROW-goals-" + item}"', f'item = "{item}"',
            f'score = "{score}"']
    if key:
        body.append(f'key = "{key}"')
    return write(folder, name, "\n".join(body) + "\n")


def chain_document(folder, objectives=2, effects_each=1, name="S2T_20261210T090000Z.md", made_at="2026-12-10T09:00:00Z", measure=True,
                   statement=None, retired=(), proposed=(), target=1, without_measure=(), no_kind=(), task_state=None, task_concerns=None):
    """A Strat2Task-shaped phase document made with the vendored spine, in the shape Strat2Task's real one has (revision 3, read from
    its shipped example): objectives `O-nn` under the strategy, effects `E-nn` under their objective and the strategy (`under`, with
    `group` the nearest) with `concerns` and a `measure` of kind moe, a task under each effect (`T-nn`, concerning `hunt:T<1000+n>.001`;
    `task_state` and `task_concerns` say another state or other concerns by task ID), one legend item. A record no person confirmed is
    in state `proposed`. `statement(id)` says an effect's words; `no_kind` names effects whose measure has a null kind."""
    items, n_eff = [phasedoc.new_item("S-01", "strategy", "A strategy.", carried=True)], 0
    for o in range(1, objectives + 1):
        oid = f"O-{o:02d}"
        items.append(phasedoc.new_item(oid, "objective", f"Objective {o} is met.", carried=True, group="S-01", under=["S-01"],
                                       state="proposed" if oid in proposed else "current"))
        for _ in range(effects_each):
            n_eff += 1
            eid = f"E-{n_eff:02d}"
            said = statement(eid) if statement else f"Effect {n_eff} holds on every workstation."
            row = {"id": f"measure-{n_eff}", "kind": None if eid in no_kind else "moe", "indicator": "count at the weekly check", "target": target,
                   "target_in_words": None}
            state = "retired" if eid in retired else "proposed" if eid in proposed else "current"
            items.append(phasedoc.new_item(eid, "effect", said, state=state, carried=True, group=oid, under=[oid, "S-01"],
                                           concerns=[f"hunt:T{1000 + n_eff}.001", "workstations"],
                                           measure=row if measure and eid not in without_measure else None))
            tid = f"T-{n_eff:02d}"
            items.append(phasedoc.new_item(tid, "task", f"Do the work of effect {n_eff}.", carried=True, group=eid,
                                           state=(task_state or {}).get(tid, "current"), under=[eid, oid, "S-01"],
                                           concerns=(task_concerns or {}).get(tid, [f"hunt:T{1000 + n_eff}.001"]),
                                           shown=[{"label": "Role", "text": "Threat Analysis"}]))
    data = {"library": "s2t", "version": "0.1.0", "case": CASE, "made_at": made_at, "headline": "A chain.", "built_from": [],
            "revised_from": None, "items": items, "assumptions": [], "gaps": [], "changes": [], "proposed": [], "asked": [], "answers": [],
            "read": [], "unused": [], "suggested_timing": []}
    prepared, _ = phasedoc.prepare(data)
    path = Path(folder) / name
    path.write_text(phasedoc.render(prepared), encoding="utf-8")
    return path
