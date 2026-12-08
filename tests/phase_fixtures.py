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
REVISION = 2          # the revision of part 17 the vendored spine follows
# HUB (read only): a checkout beside this repository, or the one GOALS_HUB names. Its checker and its kit are held against this
# library only where HUB follows the same revision of part 17: a HUB that has moved on judges a newer contract.
HUB = Path(os.environ.get("GOALS_HUB") or REPO.parent / "HUB")


def hub_revision():
    """The revision of part 17 HUB's code follows (None where HUB is not there)."""
    try:
        found = re.search(r"^REVISION = (\d+)", (HUB / "hublib" / "phasedoc.py").read_text(encoding="utf-8"), re.M)
    except OSError:
        return None
    return int(found.group(1)) if found else None


HUB_SAME_REVISION = hub_revision() == REVISION and (HUB / "hublib" / "lint.py").is_file()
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


def learn_document(folder, goal, made_at="2026-12-16T09:00:00Z"):
    """A LEARN-shaped phase document with one lesson addressed to goals (it names a goal), one to another module."""
    items = [phasedoc.new_item("PRP-0001", "proposal", f"Reword {goal} so that it says which workstation groups it covers.", carried=True,
                               detail="addressed_to:goals prop-goal", shown=[{"label": "For", "text": "goals"}]),
             phasedoc.new_item("PRP-0002", "proposal", "Add the second approver to the weekly check.", carried=True,
                               detail="addressed_to:plans prop-approver", shown=[{"label": "For", "text": "plans"}])]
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


def chain_document(folder, objectives=2, effects_each=1, name="S2T_20261210T090000Z.md", made_at="2026-12-10T09:00:00Z", measure=True,
                   statement=None, retired=(), suggested=(), target=1, without_measure=()):
    """A Strat2Task-shaped phase document made with the vendored spine, in the shape Strat2Task's real one has (read from its
    shipped example): objectives `O-nn`, effects `E-nn` grouped under their objective with `detail` `up=O-nn;concerns=...` and a
    `measure` of kind moe, a task under each effect, one legend item. `statement(id)` says an effect's words."""
    items, n_eff = [phasedoc.new_item("S-01", "strategy", "A strategy.", carried=True, shown=[{"label": "Status", "text": "confirmed"}])], 0
    for o in range(1, objectives + 1):
        oid = f"O-{o:02d}"
        items.append(phasedoc.new_item(oid, "objective", f"Objective {o} is met.", carried=True, detail="up=S-01",
                                       shown=[{"label": "Serves", "text": "S-01"}, {"label": "Status", "text": "confirmed"}]))
        for _ in range(effects_each):
            n_eff += 1
            eid = f"E-{n_eff:02d}"
            said = statement(eid) if statement else f"Effect {n_eff} holds on every workstation."
            row = {"id": f"measure-{n_eff}", "kind": "moe", "indicator": "count at the weekly check", "target": target,
                   "target_in_words": None}
            shown = [{"label": "Concerns", "text": f"hunt:T{1000 + n_eff}.001, workstations"}, {"label": "Status",
                     "text": "suggested" if eid in suggested else "confirmed"}]
            items.append(phasedoc.new_item(eid, "effect", said, state="retired" if eid in retired else "current", carried=True,
                                           detail=f"up={oid};concerns=hunt:T{1000 + n_eff}.001,workstations", group=oid, shown=shown,
                                           measure=row if measure and eid not in without_measure else None))
            items.append(phasedoc.new_item(f"T-{n_eff:02d}", "task", f"Do the work of effect {n_eff}.", carried=True,
                                           detail=f"up={eid};role=PD-WRL-001;concerns=hunt:T{1000 + n_eff}.001", group=eid))
    data = {"library": "s2t", "version": "0.1.0", "case": CASE, "made_at": made_at, "headline": "A chain.", "built_from": [],
            "revised_from": None, "items": items, "assumptions": [], "gaps": [], "changes": [], "proposed": [], "asked": [], "answers": [],
            "read": [], "unused": [], "suggested_timing": []}
    prepared, _ = phasedoc.prepare(data)
    path = Path(folder) / name
    path.write_text(phasedoc.render(prepared), encoding="utf-8")
    return path
