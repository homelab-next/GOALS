"""The phase document (contract 17.3): make it, render its text from the data, read it back, check it, compare two.

The data is the truth. Everything above the data block is rendered from the data, the same bytes every time; `render(data)`
gives the whole file. A hand edit of the data is a problem; a hand edit of the text is a note, and the data is still used.
No clock, no environment, no machine name is read here, except by `check`, which looks for the checking machine's own names.
Hostile input never gives a traceback: `parse` and `check` answer with notes and problems.
"""

import json
import math
import os
import re
from pathlib import Path

from . import registry as registry_module
from .canon import canonical, sha256, sha256_bytes
from .text import HEX, TEXT_CAP, TOKEN, is_one_line, is_time, one_line

REVISION = 2                      # the revision of part 17 this code follows (docs/contract-17.md)
SCHEMA = "phase-document/1"
LABEL = "json phase-document/1"
STATES = ("current", "proposed", "retired")
CHANGES = ("added", "changed", "retired")
CAUSES = ("upstream-item", "decision", "lesson", "proposal", "owner-line", "answer", "outcome", "issue", "ledger-row", "record")
RECORD_CAUSES = ("outcome", "issue", "ledger-row", "record")        # A4: a cause that names a handed-in record
MEASURE_KINDS = ("mop", "moe")
MEASURE_OPS = ("at-least", "at-most", "equals")
LEGEND_HEADING = "### How to read this"
PROPOSED_HEADING = "### Proposed, not applied"
SHOWN_RESERVED = ("ID", "Kind", "What", "State", "Why")
SHOWN_LABEL_CAP = 40
INPUT_KINDS = ("phase-document", "record", "folder", "catalogue", "answer", "text", "unusable")
NEEDS = ("gap", "proposal", "decision")
READ_KINDS = ("decision", "lesson")
EFFECTS = ("applied", "nothing-to-change", "stale", "counts-for-nothing")
STALE = "a decision no longer matches what it was made about"
MAX_BYTES = 4_000_000
MAX_DEPTH = 24
SCREEN_LINES = 40
SCREEN_WIDTH = 120
GROUP_CAP = 60
LISTS = ("built_from", "items", "assumptions", "gaps", "for_a_person", "changes", "proposed", "asked", "answers", "read",
         "unused", "suggested_timing")
KEYS = ("schema", "library", "version", "case", "made_at", "headline", "built_from", "revised_from", "items", "assumptions",
        "gaps", "for_a_person", "changes", "proposed", "asked", "answers", "read", "unused", "suggested_timing", "text_sha256",
        "sha256")
OPTIONAL_KEYS = ("view_of", "view_for")                  # present together, only in a view (A8)
_TOP = {"schema": str, "library": str, "version": str, "headline": str, "text_sha256": str, "sha256": str, "view_of": str, "view_for": str}
_NULL = type(None)
# 17.3 "Rows": key -> (types, required). A key that is not here, a missing required key or another type makes the data unusable.
_ROW = {
    "built_from": {"name": (str, 1), "kind": (str, 1), "sha256": (str, 1), "members": (int, 0), "view_of": (str, 0)},
    "items": {"id": (str, 1), "kind": (str, 1), "text": (str, 1), "state": (str, 1), "detail": (str, 0), "group": (str, 0),
              "rests_on": (list, 1), "recommended": (bool, 0), "because": (str, 0), "legend": (bool, 0), "shown": (list, 0),
              "measure": (dict, 0), "sha256": (str, 1), "carried": (bool, 0)},
    "assumptions": {"id": (str, 1), "text": (str, 1), "stands_for": (str, 1), "carried": (bool, 0)},
    "gaps": {"id": (str, 1), "text": (str, 1), "closes": (str, 1), "for": (str, 1), "question": (str, 0), "carried": (bool, 0)},
    "for_a_person": {"kind": (str, 1), "id": (str, 1), "text": (str, 1), "carried": (bool, 0)},
    "changes": {"item": (str, 1), "change": (str, 1), "cause": (dict, 1)},
    "proposed": {"id": (str, 1), "item": ((str, _NULL), 1), "change": (str, 1), "text": (str, 1), "cause": (dict, 1),
                 "carried": (bool, 0)},
    "asked": {"id": (str, 1), "module": (str, 1), "question": (str, 1)},
    "answers": {"asked": (str, 1), "input": (str, 1)},
    "read": {"kind": (str, 1), "input": (str, 1), "id": (str, 1), "effect": (str, 1)},
    "unused": {"name": (str, 1), "why": (str, 1), "fault": (bool, 1), "role": (str, 0)},
    "suggested_timing": {"text": (str, 1), "label": (str, 1), "carried": (bool, 0)},
}
_CAUSE = {"kind": (str, 1), "input": (str, 1), "id": (str, 0), "name": (str, 0)}
_REVISED = {"name": (str, 1), "sha256": (str, 1)}
_REST = {"input": (str, 1), "id": (str, 1)}
_SHOWN = {"label": (str, 1), "text": (str, 1)}
_MEASURE = {"id": (str, 1), "kind": (str, 1), "indicator": (str, 1), "target": ((int, bool, dict, _NULL), 1),
            "target_in_words": ((str, _NULL), 1)}
_TARGET = {"op": (str, 1), "value": (int, 1)}
FAMILY_NAME = re.compile(r"\b[A-Z0-9]{1,16}_[0-9]{8}T[0-9]{6}Z\.md\b")
FILE_NAME = re.compile(r"([A-Za-z0-9]{1,16})_([0-9]{8}T[0-9]{6}Z)\.md")
# A9: a path STARTS a token with `/`, a segment and another `/` or a file-like name; or `~/`, a drive letter path, a UNC path, `file://`
_PATH = re.compile(r"(?<![^\s(\[{<\"'`,;])(?:/(?:[\w.@+-]+/|(?=[\w.@+-]*\.[\w@+-])[\w.@+-]+)|~/)|(?<![\w])[A-Za-z]:[\\/]|file://|\\\\[\w.-]+\\")
_HASHLIKE = re.compile(r"(?<![0-9A-Fa-f])(?=[0-9a-fA-F]*[0-9])[0-9a-fA-F]{7,}(?![0-9A-Fa-f])")
_CLOCK = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2})?Z?|(?<![0-9:])[0-9]{1,2}:[0-9]{2}:[0-9]{2}(?![0-9:])")
_COMPACT = re.compile(r"(?<![A-Za-z0-9_])[0-9]{8}T[0-9]{6}Z")
_FENCE = re.compile(r"^(`{3,})(.*)$")
NAME_STOPLIST = ("root", "user", "admin", "test", "host", "localhost", "case", "demo", "data")


# ---------------------------------------------------------------- the pieces

def item_sha256(item):
    """The hash of an item (17.3, R3, A1, A3, A5): the canonical JSON of exactly id, kind, text, detail, group, rests_on (the sorted
    list of the IDs only), recommended (false when absent), because, legend (false when absent), shown and measure; an absent key is
    null. Not the state; not the input hashes."""
    ids = sorted(row.get("id") for row in item.get("rests_on", []) if isinstance(row, dict) and isinstance(row.get("id"), str))
    return sha256({"id": item.get("id"), "kind": item.get("kind"), "text": item.get("text"), "detail": item.get("detail"),
                   "group": item.get("group"), "rests_on": ids, "recommended": item.get("recommended") is True,
                   "because": item.get("because"), "legend": item.get("legend") is True, "shown": item.get("shown"),
                   "measure": item.get("measure")})


def data_hash(data):
    """The DATA HASH: the SHA-256 of the canonical JSON of every key but `sha256`. It covers `text_sha256`."""
    return sha256({key: value for key, value in data.items() if key != "sha256"})


def text_hash(text):
    """`text_sha256`: the SHA-256 of the UTF-8 text above the data block, line ends as a line feed."""
    return sha256_bytes(text.encode("utf-8"))


def new_item(id, kind, text, state="current", rests_on=(), recommended=False, because=None, detail=None, group=None,
             carried=False, legend=False, shown=None, measure=None):
    """An item as a module builds it; `prepare` fills its sha256."""
    item = {"id": id, "kind": kind, "text": text, "state": state, "rests_on": [dict(row) for row in rests_on]}
    if recommended:
        item["recommended"], item["because"] = True, because or ""
    if detail:
        item["detail"] = detail
    if group:
        item["group"] = group
    if legend:
        item["legend"] = True
    if shown:
        item["shown"] = [dict(row) for row in shown]
    if measure:
        item["measure"] = dict(measure)
    if carried:
        item["carried"] = True
    return item


def file_name(token, made_at):
    """`<TOKEN>_<YYYYMMDDTHHMMSSZ>.md` (17.6). ValueError for a token or time that is not one."""
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9]{1,16}", token):
        raise ValueError("not a token")
    if not is_time(made_at):
        raise ValueError("--made-at must be a real UTC time, YYYY-MM-DDTHH:MM:SSZ")
    return f"{token.upper()}_{made_at.replace('-', '').replace(':', '')}.md"


def write(folder, token, made_at, text):
    """Write the document into `folder` under the name of 17.6 and return that NAME (never a path). A file that exists is
    never written over: FileExistsError. A folder that does not exist: FileNotFoundError."""
    name = file_name(token, made_at)
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError("the folder does not exist")
    with open(folder / name, "xb") as handle:
        handle.write(text.encode("utf-8"))
    return name


def exit_code(data):
    """The exit code a module ends with (17.2): 3 when an `unused` row has fault: true, else 0. Nothing else decides it."""
    return 3 if any(row.get("fault") for row in data.get("unused", [])) else 0


# ---------------------------------------------------------------- shape and preparing

def _is(value, kinds):
    kinds = kinds if isinstance(kinds, tuple) else (kinds,)
    if isinstance(value, bool):
        return bool in kinds
    if isinstance(value, int):
        return int in kinds
    return isinstance(value, kinds)


def _name(kinds):
    kinds = kinds if isinstance(kinds, tuple) else (kinds,)
    return " or ".join("null" if k is _NULL else k.__name__ for k in kinds)


def _row_problems(row, spec, label):
    found = [f"{label}: the key {_short(k)} is not one the row has" for k in row if k not in spec]
    for key, (kinds, required) in spec.items():
        if key not in row:
            if required:
                found.append(f"{label}: {key} is missing")
        elif not _is(row[key], kinds):
            found.append(f"{label}: {key} is not a {_name(kinds)}")
    return found


def shape_problems(data, final=True):
    """What is wrong with the shape of the data: the keys, types and rows of 17.3. Nothing about meaning."""
    if not isinstance(data, dict):
        return ["the data is not an object"]
    found = [f"the key {_short(k)} is not one the document has" for k in data if k not in KEYS and k not in OPTIONAL_KEYS]
    if final:
        found += [f"{key} is missing" for key in KEYS if key not in data]
        if ("view_of" in data) != ("view_for" in data):
            found.append("view_of and view_for are present together or not at all")
    for key, kind in _TOP.items():
        if key in data and not _is(data[key], kind):
            found.append(f"{key} is not a {kind.__name__}")
    for key in ("case", "made_at"):
        if key in data and data[key] is not None and not isinstance(data[key], str):
            found.append(f"{key} is not a text or null")
    last = data.get("revised_from")
    if last is not None:
        found += _row_problems(last, _REVISED, "revised_from") if isinstance(last, dict) else ["revised_from is not an object or null"]
    for key in LISTS:
        rows = data.get(key, [])
        if not isinstance(rows, list):
            found.append(f"{key} is not a list")
            continue
        for number, row in enumerate(rows, 1):
            label = f"{key} row {number}"
            if not isinstance(row, dict):
                found.append(f"{label} is not an object")
                continue
            found += _row_problems(row, _ROW[key], label)
            if key == "items" and isinstance(row.get("rests_on"), list):
                for rest in row["rests_on"]:
                    found += _row_problems(rest, _REST, f"{label}: rests_on") if isinstance(rest, dict) else [f"{label}: rests_on rows are objects"]
            if key in ("changes", "proposed") and isinstance(row.get("cause"), dict):
                found += _row_problems(row["cause"], _CAUSE, f"{label}: cause")
            if key == "items":
                for number_, shown in enumerate(row.get("shown") if isinstance(row.get("shown"), list) else [], 1):
                    found += _row_problems(shown, _SHOWN, f"{label}: shown row {number_}") if isinstance(shown, dict) \
                        else [f"{label}: shown rows are objects"]
                if isinstance(row.get("measure"), dict):
                    found += _row_problems(row["measure"], _MEASURE, f"{label}: measure")
                    if isinstance(row["measure"].get("target"), dict):
                        found += _row_problems(row["measure"]["target"], _TARGET, f"{label}: measure target")
    return found


def _clean(value, cuts):
    if isinstance(value, str):
        line, cut = one_line(value, TEXT_CAP)
        if cut:
            cuts.append(line[:40])
        return line
    if isinstance(value, dict):
        return {_clean(str(key), cuts) if not isinstance(key, str) else one_line(key, 100)[0]: _clean(inner, cuts)
                for key, inner in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(inner, cuts) for inner in value]
    if isinstance(value, float):
        raise ValueError("a floating-point number cannot be in a phase document")
    return value


def for_a_person(data):
    """The rows of section 2, derived: every gap for a person, every proposed row (a new item is `proposal`, a change to an
    item is `decision`) and every decision that no longer matches what it was made about."""
    rows = []
    for gap in data.get("gaps", []):
        if gap.get("for") == "person":
            row = {"kind": "gap", "id": gap.get("id", ""), "text": f"{gap.get('text', '')} To close it: {gap.get('closes', '')}"}
            rows.append({**row, "carried": True} if gap.get("carried") else row)
    for prop in data.get("proposed", []):
        new = prop.get("item") is None
        row = {"kind": "proposal" if new else "decision", "id": prop.get("id", ""),
               "text": ("Take or leave: " if new else "Decide: ") + prop.get("text", "")}
        rows.append({**row, "carried": True} if prop.get("carried") else row)
    for note in data.get("read", []):
        if note.get("effect") == "stale":
            rows.append({"kind": "decision", "id": note.get("id", ""), "text": STALE})
    return rows


def prepare(data, strict=True):
    """(the data as it will be written, the beginnings of the texts that were cut). Every text becomes one line of at most
    400 characters; the item hashes, `text_sha256` and the data hash are set. ValueError for what no module should hand in: a
    float, or the wrong shape."""
    cuts = []
    out = _clean(json.loads(json.dumps(data)), cuts) if not _has_float(data) else _clean(data, cuts)
    out["schema"] = SCHEMA
    for key in LISTS:
        out.setdefault(key, [])
    for key in ("case", "made_at", "revised_from"):
        out.setdefault(key, None)
    out.setdefault("headline", "")
    for item in out["items"]:
        if isinstance(item, dict):
            item.setdefault("rests_on", [])
    out.pop("text_sha256", None)
    out.pop("sha256", None)
    for item in out["items"]:
        if isinstance(item, dict):
            item["sha256"] = item_sha256(item)
    problems = shape_problems({**out, "text_sha256": "", "sha256": ""})
    if problems and strict:
        raise ValueError(problems[0])
    if "for_a_person" not in data:
        out["for_a_person"] = for_a_person(out)
    out = {key: out[key] for key in sorted(out)}
    return seal(out), cuts


def seal(data):
    """The data with `text_sha256` and the data hash set (the item hashes are left as they are)."""
    out = {key: value for key, value in data.items() if key not in ("text_sha256", "sha256")}
    out["text_sha256"] = text_hash(render_text(out))
    out = {key: out[key] for key in sorted(out)}
    out["sha256"] = data_hash(out)
    return out


def _has_float(value):
    if isinstance(value, float):
        return True
    if isinstance(value, dict):
        return any(_has_float(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return any(_has_float(v) for v in value)
    return False


def make(data, strict=True):
    """The Markdown file for a module's data: the text of sections 1 to 8, then the block holding the canonical JSON. With
    strict=False a row of the wrong shape is written as it is (for tests that need a document the checks must refuse)."""
    return render(prepare(data, strict)[0])


# ---------------------------------------------------------------- the text

def _cell(value):
    return one_line("" if value is None else str(value), 10 ** 9)[0].replace("|", "\\|")


def _table(head, rows):
    lines = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    lines += ["| " + " | ".join(_cell(c) for c in row) + " |" for row in rows]
    return lines


def _cause_text(cause):
    if not isinstance(cause, dict):
        return "no cause"
    return " ".join(part for part in (cause.get("kind"), cause.get("name"), cause.get("id")) if part)


def display_order(items):
    """[(item, depth, heading)] in the order one part of section 3 prints them (17.3 "Grouping", R9, A10): first the items with no
    heading, then each heading in the order of its first item. An item whose `group` is the ID of another item of `items` is a child
    of it: printed directly under it, at the depth one more, with its parent's heading. Items in a cycle of groups are still printed."""
    ids = {i.get("id") for i in items}
    kids, top = {}, []
    for item in items:
        group = item.get("group")
        if isinstance(group, str) and group in ids and group != item.get("id"):
            kids.setdefault(group, []).append(item)
        else:
            top.append(item)
    out, done = [], set()

    def put(item, depth, heading):
        if item.get("id") in done:
            return
        done.add(item.get("id"))
        out.append((item, depth, heading))
        for kid in kids.get(item.get("id"), []):
            put(kid, depth + 1, heading)

    heads = []
    for item in top:
        heading = item.get("group") if isinstance(item.get("group"), str) else None
        if heading is not None and heading not in heads:
            heads.append(heading)
    for heading in [None, *heads]:
        for item in top:
            if (item.get("group") if isinstance(item.get("group"), str) else None) == heading:
                put(item, 0, heading)
    for item in items:                                # an item in a group cycle is still printed
        put(item, 0, None)
    return out


def _tables(items):
    """The lines of one part of section 3 (the work, or the legend): group by group, table by table per kind, a child under its parent."""
    out = []
    order = display_order(items)
    by_heading, heads = {}, []
    for entry in order:
        if entry[2] not in by_heading:
            by_heading[entry[2]] = []
            heads.append(entry[2])
        by_heading[entry[2]].append(entry)
    for heading in heads:
        entries = by_heading[heading]
        if heading is not None:
            out += ["", f"**{_cell(heading)}**"]
        tables, kinds = {}, []
        owner = None
        for entry in entries:                                   # a table is a kind of a top-level item, with what is under it
            if entry[1] == 0:
                owner = entry[0].get("kind", "")
                if owner not in tables:
                    tables[owner] = []
                    kinds.append(owner)
            tables[owner].append(entry)
        for kind in kinds:
            rows = tables[kind]
            states = sorted({e[0].get("state", "") for e in rows})
            held = sorted({e[0].get("kind", "") for e in rows}, key=lambda k: (k != kind, k))
            why = any(e[0].get("recommended") for e in rows)
            labels = []
            for e in rows:
                for row in e[0].get("shown") or []:
                    if isinstance(row, dict) and row.get("label") not in labels:
                        labels.append(row.get("label"))
            note = [f"every row below is {states[0]}" if len(states) == 1 else "the state of each row is shown"]
            if why:
                note.append("R marks a recommendation and gives its reason")
            if any(e[1] for e in rows):
                note.append("an arrow marks an item grouped under the one above it")
            out += ["", f"**{', '.join(_cell(k) for k in held)}** (" + "; ".join(note) + ")", ""]
            head = ["ID", "What"] + (["Kind"] if len(held) > 1 else []) + (["State"] if states != ["current"] else []) \
                + (["Why"] if why else []) + [_cell(label) for label in labels]
            body = []
            for item, depth, _ in rows:
                line = ["\u21b3 " * depth + item.get("id", ""), item.get("text", "")]
                if len(held) > 1:
                    line.append(item.get("kind", ""))
                if states != ["current"]:
                    line.append(item.get("state", ""))
                if why:
                    line.append("R: " + item.get("because", "") if item.get("recommended") else "")
                mine = {r.get("label"): r.get("text") for r in item.get("shown") or [] if isinstance(r, dict)}
                line += [mine.get(label, "") for label in labels]
                body.append(line)
            out += _table(head, body)
    return out[1:] if out and out[0] == "" else out


def _items_section(items):
    """Section 3 (17.3): the actionable items, then `### How to read this` and the legend items (A1)."""
    if not items:
        return ["Nothing is asked to be done: there are no items."]
    work = [i for i in items if i.get("legend") is not True]
    legend = [i for i in items if i.get("legend") is True]
    out = _tables(work) if work else ["Nothing is asked to be done: only the way to read this follows."]
    if legend:
        out += ["", LEGEND_HEADING, ""] + _tables(legend)
    return out


def module_line(data):
    g = data.get
    return f"Module {g('library', '')} {g('version', '')}. Case {g('case') or 'none'}. Made {g('made_at') or 'time not given'}."


def render_text(data):
    """The text above the data block, from the data only (17.3, R14): `# <headline>`, the module line, then the sections of 17.3
    in order, each under its exact heading and printed even when it is empty. Ends with the heading of section 9 and a blank
    line. The same data gives the same bytes."""
    g = data.get
    out = [f"# {g('headline') or 'A phase document'}", "", module_line(data), ""]
    out += ["## 2. Needs a person", ""]
    needs = g("for_a_person", [])
    out += _table(["Kind", "ID", "What is needed"], [[r.get("kind"), r.get("id"), r.get("text")] for r in needs]) \
        if needs else ["Nothing waits for a person."]
    out += ["", "## 3. What to do", ""] + _items_section(g("items", []))
    out += ["", "## 4. Assumptions", ""]
    rows = g("assumptions", [])
    out += _table(["ID", "Assumed", "Stands for"], [[r.get("id"), r.get("text"), r.get("stands_for")] for r in rows]) \
        if rows else ["Nothing was assumed."]
    out += ["", "## 5. Gaps", ""]
    rows = g("gaps", [])
    out += _table(["ID", "Gap", "What would close it", "For"], [[r.get("id"), r.get("text"), r.get("closes"), r.get("for")]
                                                                  for r in rows]) if rows else ["No gap."]
    out += ["", "## 6. What changed since the last one", ""]
    last = g("revised_from")
    changes, proposed = g("changes", []), g("proposed", [])
    if not last:
        out.append("This is the first of its kind here: there is nothing to compare with.")
    elif not changes and not proposed:
        out.append(f"Nothing changed since {_cell(last.get('name'))}.")
    else:
        out.append(f"Compared with {_cell(last.get('name'))}.")
        if changes:
            out += [""] + _table(["Item", "Change", "Cause"], [[r.get("item"), r.get("change"), _cause_text(r.get("cause"))]
                                                              for r in changes])
        else:
            out.append("No item changed.")
    if proposed:
        out += ["", PROPOSED_HEADING, "", "Each waits for a decision.", ""]
        out += _table(["ID", "Item", "Change", "Proposal", "Cause"],
                      [[r.get("id"), r.get("item") or "(a new item)", r.get("change"), r.get("text"), _cause_text(r.get("cause"))]
                       for r in proposed])
    out += ["", "## 7. Asked of other modules", ""]
    asked = g("asked", [])
    answered = {r.get("asked") for r in g("answers", [])}
    out += _table(["ID", "Module", "Question", "Answer"], [[r.get("id"), r.get("module"),
                                                            r.get("question"), "answered" if r.get("id") in answered else "no answer"]
                                                           for r in asked]) if asked else ["Nothing was asked of another module."]
    out += ["", "## 8. What it was built from", ""]
    rows = g("built_from", [])
    out += _table(["Input", "Kind", "SHA-256", "Members"], [[r.get("name"), r.get("kind"), r.get("sha256"), r.get("members", "")]
                                                           for r in rows]) if rows else ["Nothing was handed in."]
    if last:
        out += ["", f"Revised from {_cell(last.get('name'))}, data hash {last.get('sha256', '')}."]
    answers = g("answers", [])
    if answers:
        out += ["", "Answers read: " + "; ".join(f"{_cell(r.get('asked'))} ({r.get('input', '')})" for r in answers) + "."]
    read = g("read", [])
    quiet = [r for r in read if r.get("effect") == "nothing-to-change"]
    loud = [r for r in read if r.get("effect") != "nothing-to-change"]
    if quiet:
        out += ["", "Read and changed nothing: " + ", ".join(f"{_cell(r.get('kind'))} {_cell(r.get('id'))}" for r in quiet) + "."]
    if loud:
        out += ["", "Read and acted on or set aside:", ""] + _table(["Kind", "ID", "Effect"], [[r.get("kind"), r.get("id"), r.get("effect")]
                                                                                              for r in loud])
    unused = g("unused", [])
    if unused:
        out += ["", "Not used:", ""] + _table(["What", "Why"], [[(r.get("name") or "") + (" (earlier)" if r.get("role") == "earlier" else ""),
                                                               r.get("why")] for r in unused])
    timing = g("suggested_timing", [])
    if timing:
        out += [""] + [f"Suggested timing ({_cell(r.get('label'))}): {_cell(r.get('text'))}" for r in timing]
    out += ["", "## 9. Data", ""]
    return "\n".join(out) + "\n"


def render(data):
    """The whole file: the text of `render_text`, then the data block holding the canonical JSON on one line."""
    return render_text(data) + "```" + LABEL + "\n" + canonical(data).decode("utf-8") + "\n```\n"


def legend_lines(text):
    """How many lines of the text sit in the legend of section 3 (A1): from the line `### How to read this` to the line before the
    heading of section 4. Zero when there is no legend."""
    count, inside = 0, False
    for line in text.split("\n"):
        if line.startswith("## 4.") or line.startswith("## 6."):
            if inside:
                break
        if line == LEGEND_HEADING:
            inside = True
        if inside:
            count += 1
    return count


def screen_lines(text):
    """The lines of sections 1 to 5 (everything before `## 6.`), a line of more than 120 characters counted as the lines it
    wraps to. The legend (A1) is not counted: `legend_lines` says how many lines it takes, and `screens` skips them."""
    count, inside = 0, False
    for line in text.split("\n"):
        if line.startswith("## 6."):
            break
        if line.startswith("## 4."):
            inside = False
        if line == LEGEND_HEADING:
            inside = True
        if not inside:
            count += max(1, math.ceil(len(line) / SCREEN_WIDTH))
    return count


def screens(text):
    """How many screens the text of sections 1 to 5 takes: a screen is 40 lines of at most 120 characters. At least one. The legend of
    section 3 (the lines after `### How to read this`, A1) is skipped: it is how to read the document, not what to do."""
    return max(1, math.ceil(screen_lines(text) / SCREEN_LINES))


# ---------------------------------------------------------------- reading

def _pairs(pairs):
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ValueError("a key is given twice")
    return out


def _refuse(word):
    raise ValueError("not a plain JSON value")


def _no_float(word):
    raise ValueError("a floating-point number")


def depth_of(text):
    """The deepest nesting of brackets in a JSON text, outside its strings (a plain scan: no recursion)."""
    deepest = level = 0
    quoted = escaped = False
    for c in text:
        if quoted:
            if escaped:
                escaped = False
            elif c == "\\":
                escaped = True
            elif c == '"':
                quoted = False
        elif c == '"':
            quoted = True
        elif c in "[{":
            level += 1
            deepest = max(deepest, level)
        elif c in "]}":
            level -= 1
    return deepest


def loads(text, max_depth=MAX_DEPTH):
    """JSON read as hostile: a depth cap, no key twice, no float, no NaN. ValueError says why, with no value in it."""
    if depth_of(text) > max_depth:
        raise ValueError("nested too deeply")
    try:
        return json.loads(text, object_pairs_hook=_pairs, parse_float=_no_float, parse_constant=_refuse)
    except RecursionError:
        raise ValueError("nested too deeply") from None
    except json.JSONDecodeError:
        raise ValueError("not JSON") from None


def _blocks(lines):
    """[(info, first line of the body, last line of the body)] of the fenced blocks, and whether the last one was left open."""
    found, start, ticks, info, open_ = [], 0, 0, "", False
    for number, line in enumerate(lines):
        match = _FENCE.match(line)
        if not open_:
            if match:
                ticks, info, start, open_ = len(match.group(1)), match.group(2).strip(), number + 1, True
        elif match and not match.group(2).strip() and len(match.group(1)) >= ticks:
            found.append((info, start, number))
            open_ = False
    if open_:
        found.append((info, start, len(lines)))
    return found, open_


def _read_raw(source):
    """(text or None, [what is wrong]). A path is read with a size cap; bytes and text are taken as given."""
    if isinstance(source, (str, os.PathLike)) and not (isinstance(source, str) and ("\n" in source or "```" in source or len(source) > 4096)):
        try:
            path = Path(source)
            if not path.is_file():
                return None, ["not a file"]
            if path.stat().st_size > MAX_BYTES:
                return None, ["too large to read"]
            raw = path.read_bytes()
        except OSError:
            return None, ["cannot be read"]
    elif isinstance(source, bytes):
        raw = source
    else:
        raw = source.encode("utf-8", "surrogatepass") if isinstance(source, str) else None
    if raw is None or len(raw) > MAX_BYTES:
        return None, ["too large to read"]
    try:
        return raw.decode("utf-8"), []
    except UnicodeDecodeError:
        return None, ["not UTF-8 text"]


def read(source):
    """(text, data, faults, notes): the structure of a document, found in hostile input. `faults` are what 17.8 calls a
    problem of the file (no labelled block, the block not last, an unreadable block); `notes` are what a reader may go on
    with. data is None when no usable data block could be found."""
    text, why = _read_raw(source)
    if text is None:
        return None, None, [f"the document {why[0]}"], []
    lines = text.split("\n")
    blocks, open_ = _blocks(lines)
    bom = ["the file starts with a byte-order mark"] if text.startswith("\ufeff") else []
    labelled = [b for b in blocks if b[0] == LABEL]
    faults = list(bom)
    if not labelled:
        return text, None, [f"no block labelled {LABEL}"], []
    chosen = labelled[-1]
    if blocks[-1] is not chosen:
        faults.append("the data block is not the last fenced block")
    if open_ and blocks[-1] is chosen:
        faults.append("the data block is not closed")
    elif any(line.strip() for line in lines[chosen[2] + 1:]):
        faults.append("there is text after the data block")
    if len(labelled) > 1:
        faults.append("the document has more than one data block")
    body = "\n".join(lines[chosen[1]:chosen[2]])
    try:
        data = loads(body)
    except ValueError as error:
        return text, None, [*faults, f"the data block cannot be read: {error}"], []
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        return text, None, [*faults, f"the data block is not {SCHEMA}"], []
    try:
        canonical(data)
    except ValueError:
        return text, None, [*faults, "the data block holds text that cannot be encoded as UTF-8"], []
    wrong = shape_problems(data)
    if wrong:
        return text, None, [*faults, f"the data cannot be used: {wrong[0]}"], []
    return text, data, faults, []


def parse(source):
    """(data, notes) of a path (a Path, or a one-line text that names a file) or of the text itself. Hostile input is
    expected: a size cap, a depth cap, no key twice, no float. data is None when nothing usable was found; no traceback."""
    text, data, faults, notes = read(source)
    return data, [*faults, *notes]


# ---------------------------------------------------------------- comparing

def expected_changes(old, new):
    """({item ID: change word}, [problems]) of the items of `new` against those of `old` (17.5, R4). A row of `changes` is
    due for every item whose sha256 or state differs and for every item new in state current or retired; never for an item
    that is `proposed`. An item never leaves, never returns from retired and never goes back to proposed."""
    before = {i.get("id"): i for i in old.get("items", [])}
    after = {i.get("id"): i for i in new.get("items", [])}
    want, problems = {}, []
    for ident in before:
        if ident not in after:
            problems.append(f"{_short(ident)} left the items: an item is retired, never dropped")
    for ident, now in after.items():
        was = before.get(ident)
        if now.get("state") == "proposed":
            if was is not None and was.get("state") != "proposed":
                problems.append(f"{_short(ident)} was {was.get('state')} and is proposed again: a proposal leaves an item untouched")
        elif was is None:
            want[ident] = "retired" if now.get("state") == "retired" else "added"
        elif was.get("state") == "retired" and now.get("state") != "retired":
            problems.append(f"{_short(ident)} was retired and is back: an item is never reused")
        elif was.get("sha256") != now.get("sha256") or was.get("state") != now.get("state"):
            if now.get("state") == "retired" and was.get("state") != "retired":
                want[ident] = "retired"
            elif was.get("state") == "proposed":
                want[ident] = "added"
            else:
                want[ident] = "changed"
    return want, problems


def diff(old, new):
    """The rows {item, change} `changes` must hold, sorted by item."""
    return [{"item": ident, "change": word} for ident, word in sorted(expected_changes(old, new)[0].items())]


def verify_changes(old, new, changes):
    """The problems of a `changes` list: it must be exactly what `expected_changes` says, one row for each item."""
    want, problems = expected_changes(old, new)
    have = {}
    for row in changes:
        item = row.get("item")
        if item in have:
            problems.append(f"changes names {_short(item)} twice")
        have[item] = row.get("change")
        if item not in want:
            problems.append(f"changes holds {_short(row.get('change'))} of {_short(item)}, which is not a difference")
        elif want[item] != row.get("change"):
            problems.append(f"changes says {_short(row.get('change'))} of {_short(item)}, the difference is {want[item]}")
    problems += [f"{_short(item)} is {word} but changes has no row for it" for item, word in want.items() if item not in have]
    return problems


# ---------------------------------------------------------------- checking

def machine_names():
    """The names of the machine and the account this process runs as: what a document must not say (17.8). A name of fewer
    than 4 characters, or a common word, is left out."""
    import getpass
    import socket
    names = set()
    for fetch in (socket.gethostname, getpass.getuser):
        try:
            names.add(fetch())
        except Exception:
            pass
    return sorted(n for n in names if len(n) >= 4 and n.casefold() not in NAME_STOPLIST)


def _all_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for inner in value.values():
            yield from _all_strings(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _all_strings(inner)


def scannable(value, path="", skip=None):
    """(path, string) of every string of the data that 17.8 scans for a path, a name or a clock time. Left out: `made_at`, the
    hashes, the `name` of an input and everything in a row that carries `carried: true`; their strings go into `skip`."""
    skip = set() if skip is None else skip
    found = []
    if isinstance(value, dict):
        if value.get("carried") is True:
            skip.update(_all_strings(value))
            return found, skip
        for key, inner in value.items():
            if key in ("made_at", "sha256", "text_sha256", "input"):
                continue
            if key == "name":
                skip.update(_all_strings(inner))
                continue
            more, _ = scannable(inner, f"{path}.{key}" if path else key, skip)
            found += more
    elif isinstance(value, list):
        for number, inner in enumerate(value):
            more, _ = scannable(inner, f"{path}[{number}]", skip)
            found += more
    elif isinstance(value, str):
        found.append((path, value))
    return found, skip


def _leaks(pairs, made_at, names):
    """The problems of 17.8's 'must not appear' in some (where, string) pairs: an absolute path, the name of the machine or
    the account, a clock time other than `made_at`."""
    problems = []
    for where, value in pairs:
        scrub = FAMILY_NAME.sub(" ", value)
        if made_at:
            scrub = scrub.replace(made_at, " ").replace(made_at.replace("-", "").replace(":", ""), " ")
        for pattern, what in ((_PATH, "an absolute path"), (_CLOCK, "a clock time"), (_COMPACT, "a clock time")):
            if pattern.search(scrub):
                problems.append(f"{where} holds {what}")
        for name in names:
            if re.search(rf"(?<![A-Za-z0-9]){re.escape(name)}(?![A-Za-z0-9])", scrub, re.I):
                problems.append(f"{where} holds the name of the machine or the account")
    return problems


def _short(value):
    return one_line(str(value), 60)[0]


def _oneline(value, empty=False):
    return isinstance(value, str) and (empty or value != "") and is_one_line(value)


def _token(value):
    return isinstance(value, str) and TOKEN.fullmatch(value) is not None


def _module_ok(registry, word, label, problems):
    module = registry.find(word)
    if module is None:
        problems.append(f"{label} is not a module of the registry")
    elif module["token"] != word:
        problems.append(f"{label} is an alias: the token is {module['token']}")


def _shown_problems(item, label, add):
    """The rules of `shown` and `measure` (17.3 Rows, A3, A5) that the shape does not say."""
    seen = set()
    for number, row in enumerate(item.get("shown") or [], 1):
        if not isinstance(row, dict):
            continue
        name = row.get("label")
        if not _oneline(name) or len(name) > SHOWN_LABEL_CAP or name in SHOWN_RESERVED:
            add(f"{label}: shown row {number} needs a label of one to {SHOWN_LABEL_CAP} characters that no fixed column has")
        if name in seen:
            add(f"{label}: shown label {_short(name)} is used twice")
        seen.add(name)
        if not _oneline(row.get("text")):
            add(f"{label}: shown row {number} needs its text in one line")
        elif item.get("carried") is not True and isinstance(row.get("text"), str) and _HASHLIKE.search(row["text"]):
            add(f"{label}: shown row {number} holds a hash-like run: that is shown only in a carried row")


def _measure_problems(item, label, add):
    measure = item.get("measure")
    if not isinstance(measure, dict):
        return
    if not _token(measure.get("id")):
        add(f"{label}: a measure's id is a plain token")
    if measure.get("kind") not in MEASURE_KINDS:
        add(f"{label}: a measure's kind is one of {', '.join(MEASURE_KINDS)}")
    if not _oneline(measure.get("indicator")):
        add(f"{label}: a measure needs its indicator in one line")
    if isinstance(measure.get("target_in_words"), str) and not _oneline(measure["target_in_words"]):
        add(f"{label}: target_in_words is one line or null")
    target = measure.get("target")
    if isinstance(target, dict):
        if target.get("op") not in MEASURE_OPS:
            add(f"{label}: a measure target's op is one of {', '.join(MEASURE_OPS)}")
        if isinstance(target.get("value"), bool):
            add(f"{label}: a measure target's value is a whole number")


def _data_problems(data, registry, file=None):
    problems = []
    add = problems.append
    for key in ("version", "headline"):
        if not _oneline(data.get(key)):
            add(f"{key} is not one line of text")
    if data.get("case") is not None and not _oneline(data["case"]):
        add("case is not one line of text")
    if data.get("made_at") is not None and not is_time(data["made_at"]):
        add("made_at is not a UTC time")
    if not HEX.fullmatch(data.get("text_sha256", "")):
        add("text_sha256 is not 64 lower-case hex digits")
    if "view_of" in data and not HEX.fullmatch(data["view_of"]):
        add("view_of is not the 64-digit data hash of the full document")
    if "view_for" in data and not _oneline(data["view_for"]):
        add("view_for is not one line of text")
    view = "view_of" in data
    _module_ok(registry, data.get("library"), f"library {_short(data.get('library'))}", problems)
    if file is not None and FILE_NAME.fullmatch(file):
        token, stamp = FILE_NAME.fullmatch(file).groups()
        if token.casefold() != str(data.get("library")).casefold():
            add("the file name's token is not the library")
        if data.get("made_at") is None or data["made_at"].replace("-", "").replace(":", "") != stamp:
            add("the file name's time is not made_at")
    for key in LISTS:
        for number, row in enumerate(data.get(key, []), 1):
            for field, value in row.items():
                if isinstance(value, str) and field not in ("sha256", "input", "text_sha256") and not is_one_line(value):
                    add(f"{key} row {number}: {field} is not one line of at most {TEXT_CAP} characters")
    sha_in = {row.get("sha256") for row in data.get("built_from", [])}
    folders = any(r.get("kind") == "folder" for r in data.get("built_from", []))
    seen_rows = set()
    for number, row in enumerate(data.get("built_from", []), 1):
        name = row.get("name", "")
        if not HEX.fullmatch(row.get("sha256", "")):
            add(f"built_from row {number} has no hash")
        if not name or "/" in name or "\\" in name:
            add(f"built_from row {number}: the name must be a name with no folder path")
        if row.get("kind") not in INPUT_KINDS:
            add(f"built_from row {number}: kind {_short(row.get('kind'))} is not one of the kinds of 17.4")
        if (row.get("kind") == "folder") != ("members" in row):
            add(f"built_from row {number}: a folder, and only a folder, needs the count of its members")
        elif "members" in row and row["members"] < 0:
            add(f"built_from row {number}: the count of members is not negative")
        if "view_of" in row and (row.get("kind") != "phase-document" or not HEX.fullmatch(row["view_of"])):
            add(f"built_from row {number}: view_of is the data hash of the full document, and only a phase document is a view")
        if (name, row.get("sha256")) in seen_rows:
            add(f"built_from names {_short(name)} twice")
        seen_rows.add((name, row.get("sha256")))
    last = data.get("revised_from")
    if last is not None:
        if not (_oneline(last.get("name")) and HEX.fullmatch(last.get("sha256", ""))):
            add("revised_from needs a name and a data hash")
        elif last["sha256"] not in sha_in and not folders:
            add("revised_from is not among what the document was built from")
    items, ids, group_of = {}, set(), {}
    for item in data.get("items", []):
        ident = item.get("id", "")
        label = f"item {_short(ident)}"
        if not _token(ident):
            add(f"{label}: an ID is a plain token")
        if ident in items:
            add(f"{label} is given twice")
        items[ident] = item
        if item.get("state") not in STATES:
            add(f"{label}: state is not one of {', '.join(STATES)}")
        if not _oneline(item.get("kind")) or not _oneline(item.get("text")):
            add(f"{label} needs a kind and a text")
        if item.get("sha256") != item_sha256(item):
            add(f"{label}: its hash does not recompute")
        if ("recommended" in item) and item["recommended"] is not True:
            add(f"{label}: recommended is true or absent")
        if (item.get("recommended") is True) != ("because" in item):
            add(f"{label}: a recommendation, and only a recommendation, has a because")
        elif "because" in item and not _oneline(item["because"]):
            add(f"{label} is a recommendation with no reason")
        if "detail" in item and not _oneline(item["detail"]):
            add(f"{label}: detail is one line")           # its words are never read (A2)
        if "legend" in item and item["legend"] is not True:
            add(f"{label}: legend is true or absent")
        _shown_problems(item, label, add)
        _measure_problems(item, label, add)
        if isinstance(item.get("group"), str):
            group_of[ident] = item["group"]
            if not _oneline(item["group"]) or len(item["group"]) > GROUP_CAP:
                add(f"{label}: group is a short heading or the ID of another item")
            if item["group"] == ident:
                add(f"{label} is grouped under itself")
        shape = registry.id_shape(data.get("library"), item.get("kind"))
        if shape is not None and not shape.fullmatch(ident):
            add(f"{label} is not of the shape of a {item.get('kind')} ID")
        rows = set()
        for rest in item.get("rests_on", []):
            if not HEX.fullmatch(rest.get("input", "")) or not _oneline(rest.get("id")) or rest.get("id") == "":
                add(f"{label}: rests_on rows are the data hash of an input and an item in it")
            if (rest.get("input"), rest.get("id")) in rows:
                add(f"{label}: rests_on names a row twice")
            rows.add((rest.get("input"), rest.get("id")))
        ids.add(ident)
    for ident, group in group_of.items():
        if group in items and (items[ident].get("legend") is True) != (items[group].get("legend") is True):
            add(f"item {_short(ident)} is grouped under {_short(group)}: both are legend items or neither is")
    for ident, group in group_of.items():
        seen, at = {ident}, group
        while at in group_of and at in items:
            if at in seen:
                add(f"item {_short(ident)} is in a cycle of groups")
                break
            seen.add(at)
            at = group_of[at]
    for kind in ("assumptions", "gaps"):
        seen = set()
        for number, row in enumerate(data.get(kind, []), 1):
            label = f"{kind[:-1]} {_short(row.get('id', number))}"
            if not _token(row.get("id")) or row["id"] in seen:
                add(f"{label} needs a plain token for an ID, used once")
            seen.add(row.get("id"))
            for field in [k for k in ("text", "stands_for", "closes") if k in row]:
                if not _oneline(row[field]):
                    add(f"{label} needs its {field} in one line")
    asked = {row.get("id"): row for row in data.get("asked", [])}
    gap_ids = set()
    for gap in data.get("gaps", []):
        gap_ids.add(gap.get("id"))
        target = gap.get("for")
        if target not in ("person", "hub"):
            _module_ok(registry, target, f"gap {_short(gap.get('id'))}: for", problems)
        if "question" in gap and gap["question"] not in asked:
            add(f"gap {_short(gap.get('id'))} names a question that was not asked")
    for number, row in enumerate(data.get("suggested_timing", []), 1):
        if row.get("label") != "suggestion":
            add(f"suggested_timing row {number} is not labelled a suggestion")
        if not _oneline(row.get("text")):
            add(f"suggested_timing row {number} needs a text")
    if len(asked) != len(data.get("asked", [])) or not all(_token(i) for i in asked):
        add("an asked ID is a plain token, used once")
    for row in asked.values():
        _module_ok(registry, row.get("module"), f"question {_short(row.get('id'))}: module", problems)
        if not _oneline(row.get("question")):
            add(f"question {_short(row.get('id'))} needs its question in one line")
    answered = set()
    for row in data.get("answers", []):
        answered.add(row.get("asked"))
        if row.get("asked") not in asked:
            add("an answer names a question that was not asked")
        if row.get("input") not in sha_in and not folders:
            add("an answer's hash is not among what the document was built from")
    for ident, row in asked.items():
        if ident not in answered and not any(g.get("question") == ident and g.get("for") == row.get("module") for g in data.get("gaps", [])):
            add(f"question {_short(ident)} has no answer and no gap saying which module would close it")
    # proposed rows and the states they explain
    proposed = {}
    for row in data.get("proposed", []):
        ident, item = row.get("id"), row.get("item")
        if not _token(ident) or ident in proposed:
            add("a proposed row has a plain token for an ID, used once")
        proposed[ident] = row
        if row.get("change") not in CHANGES:
            add(f"proposed {_short(ident)}: change is not one of {', '.join(CHANGES)}")
        if not _oneline(row.get("text")):
            add(f"proposed {_short(ident)} needs its text in one line")
        if item is None:
            if items.get(ident, {}).get("state") != "proposed":
                add(f"proposed {_short(ident)} is a new item: its ID is that of an item whose state is proposed")
        elif item not in items:
            add(f"proposed {_short(ident)} names an item that is not there")
        elif ident in items:
            add(f"proposed {_short(ident)}: a change to an item has an ID no item has")
    for ident, item in items.items():
        if item.get("state") == "proposed" and proposed.get(ident, {}).get("item", 1) is not None:
            add(f"item {_short(ident)} is proposed and no proposed row says so")
    # section 2 is derived: nothing more, nothing less
    want = {(r["kind"], r["id"]): r for r in for_a_person(data)}
    have = {}
    for row in data.get("for_a_person", []):
        key = (row.get("kind"), row.get("id"))
        if key in have:
            add(f"section 2 lists {_short(key[1])} twice")
        have[key] = row
        if row.get("kind") not in NEEDS:
            add("a row of section 2 is a gap, a proposal or a decision")
        elif key not in want:
            add(f"a row of section 2 points at {_short(key[1])}, which is not for a person")
        if not _oneline(row.get("text")):
            add(f"a row of section 2 needs its line ({_short(key[1])})")
        elif key in want and want[key]["text"] == STALE and row["text"] != STALE:
            add(f"the row of section 2 for a stale decision says: {STALE}")
    for key in want:
        if key not in have:
            add(f"section 2 does not list {key[0]} {_short(key[1])}")
    # changes (a view holds fewer items than the document it views: nothing is checked about its changes, A8)
    for row in ([] if view else data.get("changes", [])):
        item = row.get("item")
        if item not in items:
            add(f"changes names {_short(item)}, which is not an item")
        if row.get("change") not in CHANGES:
            add(f"the change of {_short(item)} is not one of {', '.join(CHANGES)}")
        elif item in items:
            state = items[item].get("state")
            if state == "proposed" or (row["change"] == "retired") != (state == "retired"):
                add(f"the change of {_short(item)} ({row['change']}) does not fit its state {_short(state)}")
    if not view and len({r.get("item") for r in data.get("changes", [])}) != len(data.get("changes", [])):
        add("changes has two rows for one item")
    if not view and not data.get("revised_from") and data.get("changes"):
        add("changes holds rows but there is no earlier document to compare with")
    if not view:
        for ident in sorted({r.get("id") for r in data.get("proposed", [])} & {r.get("item") for r in data.get("changes", [])}):
            add(f"changes holds {_short(ident)}, which is only proposed")
    for label, rows in (("the change", [] if view else data.get("changes", [])), ("the proposed change", data.get("proposed", []))):
        for row in rows:
            cause, name = row.get("cause"), _short(row.get("item") or row.get("id"))
            if cause.get("kind") not in CAUSES or not HEX.fullmatch(cause.get("input", "")):
                add(f"{label} of {name} has no cause of the kinds {', '.join(CAUSES)}")
                continue
            if cause["input"] not in sha_in and not folders and label == "the change":
                add(f"the cause of {label[4:]} of {name} is not among what the document was built from")
            if cause["kind"] not in ("answer", "outcome", "issue", "record") and not _oneline(cause.get("id")):
                add(f"the cause of {label[4:]} of {name} says no ID")
            if cause["kind"] == "answer" and cause.get("id") not in asked:
                add(f"the cause of {label[4:]} of {name} is an answer to a question that was not asked")
            for field in ("id", "name"):
                if field in cause and not _oneline(cause[field], empty=True):
                    add(f"the cause of {label[4:]} of {name}: {field} is one line")
    for row in data.get("read", []):
        if row.get("kind") not in READ_KINDS or row.get("effect") not in EFFECTS or not HEX.fullmatch(row.get("input", "")) \
                or not _oneline(row.get("id")):
            add("a read row is {kind: decision or lesson, input, id, effect}")
    for row in data.get("unused", []):
        if not _oneline(row.get("name")) or not _oneline(row.get("why")) or row.get("role", "earlier") != "earlier":
            add("an unused row is {name, why, fault} and may carry role: earlier")
    return problems


HEADINGS = ("## 2. Needs a person", "## 3. What to do", "## 4. Assumptions", "## 5. Gaps", "## 6. What changed since the last one",
            "## 7. Asked of other modules", "## 8. What it was built from", "## 9. Data")
_HEXRUN = re.compile(r"(?<![0-9A-Fa-f])[0-9a-fA-F]{7,}(?![0-9A-Fa-f])")


def _cells(line):
    """The cells of a table row of the text, stripped, with `\\|` read as `|`."""
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]] if line.lstrip().startswith("|") else []


def _row_at(lines, ident):
    """The index of the first table row whose first cell, without the arrows that mark a child, is `ident`; None when there is none."""
    for number, line in enumerate(lines):
        cells = _cells(line)
        if cells and cells[0].lstrip("\u21b3 ") == ident:
            return number
    return None


def _norm(text):
    return " ".join(str(text).replace("\\|", "|").split())


def _text_problems(data, above, skip=()):
    """The structure of the text that 17.3 fixes: the first line, the module line, each heading once and in order, the legend after the
    work, the proposals under their sub-heading, what `shown` holds, and no hash or hash prefix above section 8 (a carried row's
    strings, in `skip`, are exempt). Structure only: no word of any text is read (A2)."""
    lines = above.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    found = []
    if not lines or lines[0] != "# " + str(data.get("headline")):
        found.append("the first line of the text is not `# ` and the headline")
    if len(lines) < 3 or lines[1] != "" or lines[2] != module_line(data):
        found.append("the second paragraph of the text is not the module line")
    at = []
    for heading in HEADINGS:
        here = [n for n, line in enumerate(lines) if line == heading]
        if len(here) != 1:
            found.append(f"the heading {heading!r} is not printed exactly once")
        else:
            at.append(here[0])
    if at != sorted(at):
        found.append("the section headings are not in the order of 17.3")
    if len(at) == 8:
        work = lines[at[1] + 1:at[2]]
        found += _legend_problems(data.get("items", []), work, _norm)
        found += _proposal_problems(data, work, lines[at[4] + 1:at[5]])
        flat = _norm("\n".join(work))
        for item in data.get("items", []):
            for row in item.get("shown") or []:
                if isinstance(row, dict) and not (_norm(row.get("text", "")) in flat and _norm(row.get("label", "")) in flat):
                    found.append(f"the shown row {_short(row.get('label'))} of {_short(item.get('id'))} is not in the text")
        scan = "\n".join(lines[:at[6]])
        for string in sorted(skip, key=len, reverse=True):
            scan = scan.replace(string, "\x00").replace(string.replace("|", "\\|"), "\x00")
        hashes = {v for v in _all_strings(data) if HEX.fullmatch(v)}
        for token in _HEXRUN.findall(scan):
            if len(token) >= 32 or any(h.startswith(token.lower()) for h in hashes):
                found.append("a hash or a hash prefix is printed above section 8")
                break
    return found


def _legend_problems(items, work, norm):
    """A1: with legend items the sub-heading is there once, after every actionable item and before every legend item; without, absent."""
    found = []
    marks = [n for n, line in enumerate(work) if line == LEGEND_HEADING]
    legend = [i for i in items if i.get("legend") is True]
    if len(marks) > 1 or bool(marks) != bool(legend):
        found.append(f"`{LEGEND_HEADING}` is printed once when there are legend items, and not otherwise")
    elif marks:
        for item in items:
            row = _row_at(work, item.get("id"))
            if row is None:
                continue
            if (item.get("legend") is True) != (row > marks[0]):
                found.append(f"the legend is printed after the work: {_short(item.get('id'))} is on the wrong side of `{LEGEND_HEADING}`")
    return found


def _proposal_problems(data, work, changed):
    """A2: the proposed rows are under `### Proposed, not applied` of section 6, and no proposed item is printed as changed or as applied."""
    found = []
    proposed = data.get("proposed", [])
    marks = [n for n, line in enumerate(changed) if line == PROPOSED_HEADING]
    if len(marks) > 1 or bool(marks) != bool(proposed):
        return [f"`{PROPOSED_HEADING}` is printed once when something is proposed, and not otherwise"]
    for row in proposed:
        at = _row_at(changed, row.get("id"))
        if at is None or at < marks[0]:
            found.append(f"proposed {_short(row.get('id'))} is not under `{PROPOSED_HEADING}` in `What changed`")
    held = {r.get("id") for r in proposed} | {i.get("id") for i in data.get("items", []) if i.get("state") == "proposed"}
    for ident in sorted(held):
        at = _row_at(changed, ident)
        if at is not None and marks and at < marks[0]:
            found.append(f"{_short(ident)} is only proposed but is printed among the changes")
    for item in data.get("items", []):
        if item.get("state") == "proposed":
            at = _row_at(work, item.get("id"))
            if at is not None and "proposed" not in _cells(work[at]):
                found.append(f"item {_short(item.get('id'))} is proposed but its row does not say so")
    return found


def text_above(text):
    """The text above the data block: every line before the opening fence of the last labelled block, each with its line end."""
    lines = text.split("\n")
    blocks, _ = _blocks(lines)
    labelled = [b for b in blocks if b[0] == LABEL]
    if not labelled:
        return text
    return "".join(line + "\n" for line in lines[:labelled[-1][1] - 1])


def edited(text, data):
    """Whether the text above the block is not the text the data was made with (R2): its hash is not `text_sha256`."""
    return text_hash(text_above(text)) != data.get("text_sha256")


def check(path, inputs=None, registry=None, names=None):
    """(problems, notes) of a document file (17.3 and the builder side of 17.8). A problem fails the check: the data was edited
    by hand (its hash does not recompute), or a rule of 17.3 to 17.8 is broken. A note does not: the text was edited by hand (the
    data is still used), the text is longer than two screens, or something cannot be told from the file alone. `inputs`: the paths
    the document was built from, for the checks that need them. `registry`: the registry to judge by, and to read the inputs with
    (default: the packaged one; nothing global is read otherwise, A11). `names`: the machine and account names to look for."""
    registry = registry or registry_module.default()
    text, data, faults, notes = read(path)
    problems = list(faults)
    if data is None:
        return problems, notes
    hand = edited(text, data)
    if data.get("sha256") != data_hash(data):
        problems.append("the data was edited by hand: its hash does not recompute")
    if hand:
        notes.append("the text was edited by hand: it is not the text the data was made with; the data is still used")
    problems += _data_problems(data, registry, Path(path).name if isinstance(path, (str, os.PathLike)) and "\n" not in str(path) else None)
    for kind in sorted({(data.get("library"), i.get("kind")) for i in data.get("items", [])}, key=str):
        if registry.id_shape(*kind) is None:
            notes.append(f"the kind {_short(kind[1])} of {_short(kind[0])} has no ID shape in the registry: its IDs were not shape-checked")
    if screen_lines(text) > 2 * SCREEN_LINES:
        notes.append(f"sections 1 to 5 take {screen_lines(text)} lines: more than two screens"
                     + (f" (the legend, {legend_lines(text)} lines, is not counted)" if legend_lines(text) else ""))
    if inputs is not None:
        from . import inputs as inputs_module
        problems_in, notes_in = _input_problems(data, inputs_module.read_all(inputs, registry), registry)
        problems += problems_in
        notes += notes_in
    pairs, skip = scannable(data)
    found = _leaks(pairs, data.get("made_at"), machine_names() if names is None else names)
    if not hand:
        above = text_above(text)
        problems += _text_problems(data, above, skip)
        for string in sorted(skip, key=len, reverse=True):
            above = above.replace(string, "\x00").replace(string.replace("|", "\\|"), "\x00")
        found += _leaks([("the text", above)], data.get("made_at"), machine_names() if names is None else names)
    problems += sorted(set(found))
    return problems, notes


def _person(value):
    return isinstance(value, str) and re.fullmatch(r"person:[A-Za-z0-9][A-Za-z0-9 ._@-]{0,98}", value) is not None


def _input_problems(data, loaded, registry):
    """The checks that need the inputs: 17.8, 'given the inputs as well'."""
    from . import inputs as inputs_module
    problems, notes = [], []
    add = problems.append
    view = "view_of" in data
    module = registry.find(data.get("library"))
    token = module["token"] if module else data.get("library")
    every = list(loaded._all())
    by_hash = {}
    for i in every:
        if i.sha256:
            by_hash.setdefault(i.sha256, i)
    asked = {r.get("id") for r in data.get("asked", [])}
    # one row for each input, and nothing else
    rows = {phasedoc_key(r) for r in data.get("built_from", []) if not (r.get("kind") == "answer" and r.get("name") in asked)}
    for r in loaded.built_from():
        if phasedoc_key(r) not in rows:
            add(f"the input {_short(r['name'])} has no row in built_from")
    have = {phasedoc_key(r) for r in loaded.built_from()}
    for r in data.get("built_from", []):
        if phasedoc_key(r) not in have and not (r.get("kind") == "answer" and r.get("name") in asked):
            add(f"built_from names {_short(r.get('name'))}, which is no input handed in")
    # the earlier document
    docs = loaded.documents_of(token, registry)
    last = data.get("revised_from")
    old = None
    if docs and last is None:
        add("an earlier document of this module is among the inputs but revised_from is null")
    elif docs:
        if (last["sha256"], last["name"]) != (docs[0][0].sha256, docs[0][0].name):
            add("revised_from is not the newest document of this module among the inputs")
        else:
            old = docs[0][1]
    elif last is not None:
        add("revised_from is not a document of this module among the inputs")
    named = {}
    for r in data.get("unused", []):
        named.setdefault(r.get("name"), []).append(r)

    def listed(name, fault, label, role=None):
        rows_ = [r for r in named.get(name, []) if bool(r.get("fault")) == fault and (role is None or r.get("role") == role)]
        if not rows_:
            add(f"{_short(name)} ({label}) is not listed under unused with fault: {str(fault).lower()}")

    for inp, _ in docs[1:]:
        listed(inp.name, False, "an earlier document", "earlier")
    for i in every:
        if i.kind == "unused" or i.edited_text or (i.kind == "folder" and i.fault):
            listed(i.name, True, "it could not be used, or was cut, or was edited by hand")
        if i.kind == "record":
            schema, value = i.value.get("schema"), i.value
            if schema == "phase-outcome/1" and token != "eval":
                listed(i.name, False, "an outcome goes to EVAL")
            about = value.get("about") if isinstance(value.get("about"), dict) else {}
            if schema == "phase-decision/1" and about.get("library") == token and not _person(value.get("by")):
                listed(i.name, False, "a decision that counts for nothing")
    # an ID that two records hold is used by neither
    seen = {}
    for i in every:
        if i.kind == "record" and i.value.get("schema") in ("phase-proposal/1", "phase-decision/1") and isinstance(i.value.get("id"), str):
            seen.setdefault(i.value["id"], []).append(i)
    for ident, holders in seen.items():
        if len(holders) > 1:
            for i in holders:
                listed(i.name, False, "its ID is also another record's")
    # decisions among the inputs have a row under read
    rows_read = {(r.get("kind"), r.get("id")) for r in data.get("read", [])}
    for i in every:
        if i.kind == "record" and i.value.get("schema") == "phase-decision/1" and isinstance(i.value.get("id"), str):
            about = i.value.get("about") if isinstance(i.value.get("about"), dict) else {}
            if about.get("library") == token and len(seen.get(i.value["id"], [])) == 1 and ("decision", i.value["id"]) not in rows_read:
                add(f"the decision {_short(i.value['id'])} is not under read")
    # what each item rests on
    held = loaded.ids_by_hash()
    carried = {i.get("id"): i for i in old.get("items", [])} if old else {}
    items = {i.get("id"): i for i in data.get("items", [])}
    for item in data.get("items", []):
        for rest in item.get("rests_on", []):
            key, ident = rest.get("input"), rest.get("id")
            if key in held:
                if ident not in held[key]:
                    add(f"item {_short(item.get('id'))} rests on {_short(ident)}, which its input does not hold")
                holder = by_hash.get(key)
                if holder is not None and holder.kind == "document" and item.get("state") != "proposed":
                    up = next((u for u in holder.value.get("items", []) if u.get("id") == ident), None)
                    if up is not None and up.get("state") == "proposed":
                        add(f"item {_short(item.get('id'))} rests on {_short(ident)}, which is only proposed there")
            elif old is not None:
                if rest not in carried.get(item.get("id"), {}).get("rests_on", []):
                    add(f"item {_short(item.get('id'))} rests on something that was never handed in")
            else:
                notes.append(f"item {_short(item.get('id'))} rests on an input that is not handed in")
    if old is not None and not view:
        problems += verify_changes(old, data, data.get("changes", []))
    # the causes
    person_accepts = {a.value["about"].get("item") for a in every if a.kind == "record" and a.value.get("schema") == "phase-decision/1"
                      and isinstance(a.value.get("about"), dict) and a.value.get("decision") == "accept" and _person(a.value.get("by"))}
    for table, rows_ in (("changes", [] if view else data.get("changes", [])), ("proposed", data.get("proposed", []))):
        for row in rows_:
            cause = row.get("cause", {})
            item_id = row.get("item") or row.get("id")
            name = _short(item_id)
            holders = _holders(by_hash, cause.get("input"))
            if not holders:
                if not (table == "proposed" and old is not None and row in old.get("proposed", [])):
                    add(f"the cause of {name} is not among the inputs")
                continue
            wanted = cause.get("id")
            kind = cause.get("kind")
            applied = table == "changes"
            if kind == "upstream-item":
                hit = [h for h in holders if h.kind == "document" and wanted in {u.get("id") for u in h.value.get("items", [])}]
                if row.get("change") == "retired" and applied:
                    if hit or wanted not in {r.get("id") for r in carried.get(item_id, {}).get("rests_on", [])}:
                        add(f"{name} is retired for {_short(wanted)}, which its input still holds or which it never rested on")
                elif not hit:
                    add(f"the cause of {name} names an item its input does not hold")
            elif kind == "decision":
                recs = [h.value for h in holders if h.kind == "record" and h.value.get("schema") == "phase-decision/1"
                        and h.value.get("id") == wanted]
                if not recs:
                    add(f"the cause of {name} is a decision its input does not hold")
                else:
                    about = recs[0].get("about") if isinstance(recs[0].get("about"), dict) else {}
                    if about.get("item") != item_id or about.get("library") != token:
                        add(f"the decision cited for {name} is about another item")
                    if applied and not _person(recs[0].get("by")):
                        add(f"{name} follows a decision that is not a person's: it counts for nothing")
            elif kind == "proposal":
                recs = [h.value for h in holders if h.kind == "record" and h.value.get("schema") == "phase-proposal/1"
                        and h.value.get("id") == wanted]
                if not recs:
                    add(f"the cause of {name} is a proposal its input does not hold")
                else:
                    becomes = recs[0].get("becomes") if isinstance(recs[0].get("becomes"), dict) else {}
                    if applied and not _person(recs[0].get("taken_by")):
                        add(f"{name} follows a proposal that no person took: it stays proposed")
                    if applied and row.get("change") == "retired":
                        add(f"a taken proposal makes an item: it is no reason to retire {name}")
                    if becomes.get("library") != token or (becomes.get("id") and becomes["id"] != item_id and applied):
                        add(f"the proposal cited for {name} is for another item")
            elif kind == "lesson":
                if not any(wanted in _lesson_ids(h) for h in holders):
                    add(f"the lesson cited for {name} is not in its input")
                if applied and item_id not in person_accepts:
                    add(f"{name} changed on a lesson with no `person:` decision among the inputs: a judgement is only proposed")
            elif kind == "owner-line":
                texts = [h for h in holders if h.kind == "text"]
                if applied and row.get("change") != "retired":
                    add(f"a line of the owner's text is no reason to change {name} but to retire it: a person's proposal makes items")
                if not texts:
                    add(f"the cause of {name} is a line of something that is not the owner's text")
                elif applied and (wanted in loaded.line_ids().get(texts[0].sha256, set())
                                  or wanted not in {r.get("id") for r in carried.get(item_id, {}).get("rests_on", [])}):
                    add(f"{name} is retired for a line its text still holds, or one it never rested on")
            elif kind == "answer":
                if not any(h.kind == "answer" for h in holders):
                    add(f"the cause of {name} is an answer its input is not")
            elif kind in RECORD_CAUSES:
                found = [h for h in holders if h.kind in ("record", "catalogue", "answer")]
                schema = {"outcome": "phase-outcome/1", "issue": "phase-issue/1"}.get(kind)
                if schema:
                    found = [h for h in found if h.value.get("schema") == schema]
                if kind == "ledger-row":
                    found = [h for h in found if wanted in inputs_module.row_ids(h.value)]
                if not found:
                    add(f"the cause of {name} names a record its input does not hold ({kind})")
                elif kind != "ledger-row":
                    own = found[0].value.get("id")
                    if (wanted or None) != (own if isinstance(own, str) else None):
                        add(f"the cause of {name} names {_short(wanted)}: a {kind} cause names the record's own id, or none where it has none")
    return problems, notes


def phasedoc_key(row):
    return (row.get("name"), row.get("kind"), row.get("sha256"), row.get("members"), row.get("view_of"))


def _holders(by_hash, key):
    found = by_hash.get(key)
    if found is None:
        return []
    return [found, *found.children]


def _lesson_ids(inp):
    """The IDs a record handed in answers to as a lesson: its own `id`, and for a phase-issue/1 `iss-` and the first 12 hex
    digits of the hash of the record."""
    out = set()
    for one in [inp, *inp.children]:
        if one.kind == "record":
            if isinstance(one.value.get("id"), str):
                out.add(one.value["id"])
            if one.value.get("schema") == "phase-issue/1":
                out.add("iss-" + sha256_bytes(("iss:" + one.sha256).encode("utf-8"))[:12])
    return out
