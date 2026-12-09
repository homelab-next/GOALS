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

PATCH = 2                         # revision 6 patch 2 (docs/revision-6.md, section 11: Q1, Q2); patch 1 was P1 to P9; patch 0 was delegated decisions
REVISION = 6                      # the revision of part 17 this code follows (docs/contract-17.md)
SCHEMA = "phase-document/1"
LABEL = "json phase-document/1"
STATES = ("current", "proposed", "retired")
CHANGES = ("added", "changed", "retired")
CAUSES = ("upstream-item", "decision", "lesson", "proposal", "owner-line", "answer", "outcome", "issue", "ledger-row", "record", "argument")
RECORD_CAUSES = ("outcome", "issue", "ledger-row", "record")        # A4: a cause that names a handed-in record
MEASURE_KINDS = ("mop", "moe")
MEASURE_OPS = ("at-least", "at-most", "equals")
LEGEND_HEADING = "### How to read this"
PROPOSED_HEADING = "### Proposed, not applied"
NOT_CARRIED_HEADING = "### Not carried from"                      # C8: followed by the name of the superseded document
NOT_TAKEN_HEADING = "### Not taken in from"                       # D10: followed by the name of an incorporated document
SHOWN_RESERVED = ("ID", "Kind", "What", "State", "Why", "Concerns")          # `Concerns` is the column of an item's `concerns` (C12)
NOT_ARGUMENTS = ("case", "made_at", "out", "json", "context")           # C15: what is never in `arguments`
CONCERN_REF = re.compile(r"[a-z][a-z0-9]{1,15}:[^\s]+")             # D12: split at the FIRST colon; the ID may hold colons
CONCERN_WORD = re.compile(r"[A-Za-z0-9-]+")                          # D12: a subject word: letters, digits and hyphens
ARGUMENT_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,39}")
TOKEN_WORD = re.compile(r"[a-z][a-z0-9]{1,15}")                      # a module token (17.12.2)
SHOWN_LABEL_CAP = 40
INPUT_KINDS = ("phase-document", "record", "folder", "catalogue", "answer", "text", "unusable")
NEEDS = ("gap", "proposal", "decision")
ATTENTION = "attention"             # 5.2 H1: the kind of a row of section 2 that is read, not decided
ASKS = ("change", "attention")      # 5.2 H1: what an item addressed to a module asks of it
OPAQUE_NOTE = "some items rest on a file of a folder that is neither a family record nor a phase document: only that the folder holds a file with that hash was checked"     # 5.2 H4
ATTENTION_HEADING = "### For your attention"
NO_ASKS = "an item that is for this module and does not say what it asks"     # 5.2 H1: the `stands_for` of the one assumption that reads such an item as `attention`
PROPOSAL_CUT = 200                  # 5.2 H3: a proposed child's words on its parent's line are cut at this many characters
READ_KINDS = ("decision", "lesson")
EFFECTS = ("applied", "nothing-to-change", "stale", "counts-for-nothing", "proposed", "rejected", "none-for-this-module", "noted")   # E1: the last three are new; 5.2 `noted`
LESSON_EFFECTS = ("proposed", "applied", "rejected", "nothing-to-change", "stale", "counts-for-nothing", "none-for-this-module", "noted")
ACCEPTED_NOT_APPLIED = "accepted, and this module does not know how to apply it: a person edits the input"      # E1 (c)
LESSON_MODULE = "learn"           # E1 (e): the module whose documents hold lessons; a document of it with nothing for this module is read as such
NAMES_SHOWN = 5                   # E5 (a): an `unused` row that stands for several inputs names the first five
WRONG_CASE = "a document of this module is handed in for another case"
STALE = "a decision no longer matches what it was made about"
MIB = 1024 * 1024
# 17.4 "Size limits by kind" (D4): the most a file of each kind may hold, in bytes. The checker keeps its own copy; a test holds them equal.
SIZE_LIMITS = {"catalogue": 16 * MIB, "phase-document": 4 * MIB, "record": 200_000, "text": 1 * MIB}
MAX_BYTES = SIZE_LIMITS["phase-document"]
MAX_DEPTH = 24
SCREEN_LINES = 40
SCREEN_WIDTH = 120
GROUP_CAP = 160                                        # 4.1 (A3): a `group` heading; a lane heading keeps LANE_CAP
LANE_CAP = 60
LISTS = ("built_from", "items", "assumptions", "gaps", "for_a_person", "changes", "proposed", "asked", "answers", "read",
         "unused", "suggested_timing")
KEYS = ("schema", "library", "version", "case", "made_at", "headline", "built_from", "revised_from", "items", "assumptions",
        "gaps", "for_a_person", "changes", "proposed", "asked", "answers", "read", "unused", "suggested_timing", "text_sha256",
        "sha256")
OPTIONAL_KEYS = ("view_of", "view_for", "supersedes", "incorporates", "not_carried", "not_taken_in", "arguments")   # the first two together, only in a view (A8); then C8
WHY_NOT_CARRIED = ("no-longer-serves-a-goal", "done-by-record", "replaced", "superseded-by-decision", "not-re-derived")   # C8
WHY_NOT_TAKEN_IN = ("serves-no-goal", "done-by-record", "no-longer-in-the-catalogue", "replaced", "not-re-derived")   # D10
BY_NEEDED = ("replaced", "done-by-record", "superseded-by-decision")                 # C8: the `why` words that name what settled the item
FROM_LABEL = "From"                                       # C8: the `shown` label of an item taken in from an incorporated document
_TOP = {"schema": str, "library": str, "version": str, "headline": str, "text_sha256": str, "sha256": str, "view_of": str, "view_for": str}
_NULL = type(None)
# 17.3 "Rows": key -> (types, required). A key that is not here, a missing required key or another type makes the data unusable.
_ROW = {
    "built_from": {"name": (str, 1), "kind": (str, 1), "sha256": (str, 1), "members": (int, 0), "view_of": (str, 0)},
    "items": {"id": (str, 1), "kind": (str, 1), "text": (str, 1), "state": (str, 1), "detail": (str, 0), "group": (str, 0),
              "rests_on": (list, 1), "recommended": (bool, 0), "because": (str, 0), "legend": (bool, 0), "shown": (list, 0),
              "measure": (dict, 0), "beside": (list, 0), "concerns": (list, 0), "under": (list, 0), "lane": (str, 0), "for": (str, 0),
              "asks": (str, 0), "sha256": (str, 1), "carried": (bool, 0)},
    "assumptions": {"id": (str, 1), "text": (str, 1), "stands_for": (str, 1), "carried": (bool, 0)},
    "gaps": {"id": (str, 1), "text": (str, 1), "closes": (str, 1), "for": (str, 1), "question": (str, 0), "items": (list, 0),
             "carried": (bool, 0)},
    "for_a_person": {"kind": (str, 1), "id": (str, 1), "text": (str, 1), "items": (list, 0), "carried": (bool, 0), "from": (str, 0)},
    "changes": {"item": (str, 1), "change": (str, 1), "cause": (dict, 1), "also": (list, 0)},
    "proposed": {"id": (str, 1), "item": ((str, _NULL), 1), "change": (str, 1), "text": (str, 1), "cause": (dict, 1),
                 "also": (list, 0), "carried": (bool, 0)},
    "asked": {"id": (str, 1), "module": (str, 1), "question": (str, 1)},
    "answers": {"asked": (str, 1), "input": (str, 1)},
    "read": {"kind": (str, 1), "input": (str, 1), "id": (str, 1), "effect": (str, 1), "from": (str, 0), "text": (str, 0), "under": (dict, 0)},
    "unused": {"name": (str, 1), "why": (str, 1), "fault": (bool, 1), "role": (str, 0), "count": (int, 0), "names": (list, 0)},
    "suggested_timing": {"text": (str, 1), "label": (str, 1), "carried": (bool, 0)},
}
_CAUSE = {"kind": (str, 1), "input": (str, 0), "id": (str, 0), "name": (str, 0)}      # `input` is needed for every kind but `argument` (C15)
_NOT_CARRIED = {"item": (str, 1), "text": (str, 1), "why": (str, 1), "by": (str, 0)}
_NOT_TAKEN = {"from": (str, 1), "item": (str, 1), "text": (str, 1), "why": (str, 1)}            # D10
_REVISED = {"name": (str, 1), "sha256": (str, 1)}
_REST = {"input": (str, 1), "id": (str, 1), "member": (str, 0)}      # D8: `member` is the hash of the folder member the item rests on
_SHOWN = {"label": (str, 1), "text": (str, 1)}
_BESIDE = {"label": (str, 1), "text": (str, 1), "input": (str, 0), "id": (str, 0)}      # `input` is required, except on `Also about this item` (6.1, P3)
SAME_ITEM_LABEL = "Also about this item"
BESIDE_CUT = 200                                      # C1: a `beside` text is printed cut at this many characters, with a counted note
_MEASURE = {"id": (str, 1), "kind": ((str, _NULL), 1), "indicator": (str, 1), "target": ((int, bool, dict, _NULL), 1),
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
    pre = {"id": item.get("id"), "kind": item.get("kind"), "text": item.get("text"), "detail": item.get("detail"),
           "group": item.get("group"), "rests_on": ids, "recommended": item.get("recommended") is True,
           "because": item.get("because"), "legend": item.get("legend") is True, "shown": item.get("shown"),
           "measure": item.get("measure")}
    for key in ("concerns", "under"):                       # C12, C13: in the preimage, sorted, only where the item has them
        if isinstance(item.get(key), list) and all(isinstance(x, str) for x in item[key]):
            pre[key] = sorted(item[key])
    if isinstance(item.get("for"), str):                    # D7: the module the item is addressed to, in the preimage only where present
        pre["for"] = item["for"]
    if isinstance(item.get("asks"), str):                   # 5.2 H1: what the item asks of the module it is for, in the preimage only where present
        pre["asks"] = item["asks"]
    return sha256(pre)                                      # `lane` (D6), `beside` (C1) and `state` are not in it


def data_hash(data):
    """The DATA HASH: the SHA-256 of the canonical JSON of every key but `sha256`. It covers `text_sha256`."""
    return sha256({key: value for key, value in data.items() if key != "sha256"})


def text_hash(text):
    """`text_sha256`: the SHA-256 of the UTF-8 text above the data block, line ends as a line feed."""
    return sha256_bytes(text.encode("utf-8"))


def new_item(id, kind, text, state="current", rests_on=(), recommended=False, because=None, detail=None, group=None,
             carried=False, legend=False, shown=None, measure=None, beside=None, concerns=None, under=None, lane=None, for_=None, asks=None):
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
    if beside:
        item["beside"] = [dict(row) for row in beside]
    if concerns:
        item["concerns"] = list(concerns)
    if under:
        item["under"] = list(under)
    if lane:
        item["lane"] = lane
    if for_:
        item["for"] = for_
    if asks:
        item["asks"] = asks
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
        if (data.get("supersedes") is not None) != ("not_carried" in data):
            found.append("not_carried is present exactly when supersedes names a document")
        if bool(data.get("incorporates")) != ("not_taken_in" in data):
            found.append("not_taken_in is present exactly when incorporates names a document")
    for key, kind in _TOP.items():
        if key in data and not _is(data[key], kind):
            found.append(f"{key} is not a {kind.__name__}")
    for key in ("case", "made_at"):
        if key in data and data[key] is not None and not isinstance(data[key], str):
            found.append(f"{key} is not a text or null")
    last = data.get("revised_from")
    if last is not None:
        found += _row_problems(last, _REVISED, "revised_from") if isinstance(last, dict) else ["revised_from is not an object or null"]
    sup = data.get("supersedes")
    if sup is not None:
        found += _row_problems(sup, _REVISED, "supersedes") if isinstance(sup, dict) else ["supersedes is not an object or null"]
    if "arguments" in data and not isinstance(data["arguments"], dict):
        found.append("arguments is not an object")
    for key, spec in (("incorporates", _REVISED), ("not_carried", _NOT_CARRIED), ("not_taken_in", _NOT_TAKEN)):
        if key in data and not isinstance(data[key], list):
            found.append(f"{key} is not a list")
        for number, row in enumerate(data[key] if isinstance(data.get(key), list) else [], 1):
            found += _row_problems(row, spec, f"{key} row {number}") if isinstance(row, dict) else [f"{key} row {number} is not an object"]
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
                for number_, more in enumerate(row.get("also") if isinstance(row.get("also"), list) else [], 1):
                    found += _row_problems(more, _CAUSE, f"{label}: also {number_}") if isinstance(more, dict) \
                        else [f"{label}: also rows are objects"]
            if key == "items":
                for number_, shown in enumerate(row.get("shown") if isinstance(row.get("shown"), list) else [], 1):
                    found += _row_problems(shown, _SHOWN, f"{label}: shown row {number_}") if isinstance(shown, dict) \
                        else [f"{label}: shown rows are objects"]
                for number_, beside in enumerate(row.get("beside") if isinstance(row.get("beside"), list) else [], 1):
                    found += _row_problems(beside, _BESIDE, f"{label}: beside row {number_}") if isinstance(beside, dict) \
                        else [f"{label}: beside rows are objects"]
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
            row = {"kind": "gap", "id": gap.get("id", ""), "text": f"{stopped(gap.get('text', ''))} To close it: {gap.get('closes', '')}"}
            if isinstance(gap.get("items"), list):               # E5 (b): the row lists the same IDs as the gap
                row["items"] = list(gap["items"])
            rows.append({**row, "carried": True} if gap.get("carried") else row)
    for prop in data.get("proposed", []):
        new = prop.get("item") is None
        row = {"kind": "proposal" if new else "decision", "id": prop.get("id", ""),
               "text": ("Take or leave: " if new else "Decide: ") + prop.get("text", "")}
        rows.append({**row, "carried": True} if prop.get("carried") else row)
    for note in data.get("read", []):
        if note.get("effect") == "stale":
            rows.append({"kind": "decision", "id": note.get("id", ""), "text": STALE})
    for note in data.get("read", []):                         # 5.2 H1: an item that asks for attention is read, not decided; it is listed last
        if note.get("kind") == "lesson" and note.get("effect") == "noted":
            rows.append({"kind": ATTENTION, "id": note.get("id", ""), "from": note.get("from", ""), "text": note.get("text", "")})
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


def with_items(text, items):
    """The text of a row with the IDs it is about after it (E5, 17.3): `<text>: M-01, M-02, M-03`. A row with no `items` is its text."""
    return f"{text}: {', '.join(items)}" if isinstance(items, list) and items else text


def unused_name(row):
    """The name of an `unused` row as it is printed (E5, 17.3): a row for several inputs also says how many and names the first five."""
    name = (row.get("name") or "") + (" (earlier)" if row.get("role") == "earlier" else "")
    if isinstance(row.get("count"), int) and isinstance(row.get("names"), list):
        name += f" ({row['count']} inputs: {', '.join(row['names'])}{', ...' if row['count'] > len(row['names']) else ''})"
    return name


def _cause_text(cause):
    if not isinstance(cause, dict):
        return "no cause"
    return " ".join(part for part in (cause.get("kind"), cause.get("name"), cause.get("id")) if part)


def causes_of(row):
    """Every cause of a `changes` or `proposed` row: its `cause` and the further causes of `also` (C3), those that are objects."""
    more = row.get("also") if isinstance(row.get("also"), list) else []
    return [c for c in [row.get("cause"), *more] if isinstance(c, dict)]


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


def stopped(text):
    """A sentence with its stop: `text` as it is when it ends in `.`, `!`, `?` or `:`, else with a `.` (6.1: a gap and what closes it read as two sentences)."""
    text = str(text)
    return text if not text.strip() or text.rstrip()[-1] in ".!?:" else text.rstrip() + "."


def beside_part(row):
    """One `beside` row as it is printed: `<label>: <text>`, and `<label>: <ID>: <text>` for an `Also about this item` row, which names a row of this document."""
    shown = beside_shown(str(row.get("text", "")))
    if row.get("label") == SAME_ITEM_LABEL and isinstance(row.get("id"), str):
        return f"{row.get('label', '')}: {row['id']}: {shown}"
    return f"{row.get('label', '')}: {shown}"


def beside_shown(text):
    """A `beside` text as it is printed (C1): at most 200 characters, and a counted note where it was cut."""
    return text if len(text) <= BESIDE_CUT else f"{text[:BESIDE_CUT]} [{len(text) - BESIDE_CUT} more characters]"


COLUMNS = 4                                           # D11: at most this many `shown` labels become columns of a table


def proposal_kids(items):
    """{parent ID: [proposed children]} of one part of section 3 (4.1, A5): an item in state `proposed` whose `group` is the ID of another
    item of the part is not a row of its own; its parent's line under the table ends with `Proposals: <ID>, <ID>`. Not so for a proposed
    item that is itself the parent of another, or whose parent is such a child."""
    ids = {i.get("id") for i in items}
    cands = [i for i in items if i.get("state") == "proposed" and isinstance(i.get("group"), str) and i["group"] in ids
             and i["group"] != i.get("id")]
    cand_ids = {i.get("id") for i in cands}
    parents = {i.get("group") for i in items if isinstance(i.get("group"), str)}
    out = {}
    for i in cands:
        if i["group"] not in cand_ids and i.get("id") not in parents:
            out.setdefault(i["group"], []).append(i)
    return out


def proposal_kid_ids(items):
    """The IDs of the proposed children that are not rows (`proposal_kids`), over a whole list of items split into work and legend."""
    out = set()
    for part in ([i for i in items if i.get("legend") is not True], [i for i in items if i.get("legend") is True]):
        out |= {k.get("id") for kids in proposal_kids(part).values() for k in kids}
    return out


def attention_line(row):
    """5.2 H1: one line of `### For your attention`: the sending module, the item's ID and its text."""
    return f"{row.get('from', '')} {row.get('id', '')}: {row.get('text', '')}"


def proposal_words(kid):
    """5.2 H3: a proposed child as its parent's line prints it: `<ID>: <its text>`, the text cut as a `beside` text is (counted note)."""
    return f"{kid.get('id', '')}: {beside_shown(str(kid.get('text', '')))}"


def item_line(item, columns=(), proposals=()):
    """The one line printed under the tables of a group for an item (C1, D11): `<ID>: <label>: <text>; <label>: <text>`, the item's ID,
    then the rows in this order, joined by `; `: each `shown` row whose label is not a column of its table, then `Why: <because>` for a
    recommendation, then each `beside` row (its text cut, `beside_shown`). Empty when the item has none of these."""
    parts = [f"{r.get('label', '')}: {r.get('text', '')}" for r in item.get("shown") or []
             if isinstance(r, dict) and r.get("label") not in columns]
    if item.get("recommended") is True:
        parts.append(f"Why: {item.get('because', '')}")
    parts += [beside_part(r) for r in item.get("beside") or [] if isinstance(r, dict)]
    if proposals:                                           # 4.1 (A5): the proposed children, last
        parts.append("Proposals: " + ", ".join(proposal_words(p) if isinstance(p, dict) else str(p) for p in proposals))
    return f"{item.get('id', '')}: " + "; ".join(parts) if parts else ""


def beside_line(item):
    """The line of an item's `beside` rows alone (C1): `<ID>: <label>: <text>; <label>: <text>`."""
    rows = [r for r in item.get("beside") or [] if isinstance(r, dict)]
    return f"{item.get('id', '')}: " + "; ".join(beside_part(r) for r in rows)


def _tables(items):
    """The lines of one part of section 3 (the work, or the legend): group by group; in a group the items with no lane first, then each
    lane under its heading (D6); table by table per kind, a child under its parent."""
    out = []
    kids_of = proposal_kids(items)
    gone = {k.get("id") for kids in kids_of.values() for k in kids}
    order = display_order([i for i in items if i.get("id") not in gone])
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
        owner, lane_of = None, {}
        for entry in entries:                                   # a child is listed in the lane of its parent
            if entry[1] == 0:
                owner = entry[0]
            lane_of[id(entry)] = owner.get("lane") if isinstance(owner, dict) and isinstance(owner.get("lane"), str) else None
        lanes = [None]
        for entry in entries:
            if lane_of[id(entry)] not in lanes:
                lanes.append(lane_of[id(entry)])
        for lane in lanes:
            part = [e for e in entries if lane_of[id(e)] == lane]
            if not part:
                continue
            if lane is not None:
                out += ["", f"*{_cell(lane)}*"]
            tables, kinds = {}, []
            owner = None
            for entry in part:                                  # a table is a kind of a top-level item, with what is under it
                if entry[1] == 0:
                    owner = entry[0].get("kind", "")
                    if owner not in tables:
                        tables[owner] = []
                        kinds.append(owner)
                tables[owner].append(entry)
            for kind in kinds:
                rows = tables[kind]
                lines = []
                states = sorted({e[0].get("state", "") for e in rows})
                held = sorted({e[0].get("kind", "") for e in rows}, key=lambda k: (k != kind, k))
                why = any(e[0].get("recommended") for e in rows)
                labels = []
                for e in rows:
                    for row in e[0].get("shown") or []:
                        if isinstance(row, dict) and row.get("label") not in labels:
                            labels.append(row.get("label"))
                labels = labels[:COLUMNS]
                note = [f"every row below is {states[0]}" if len(states) == 1 else "the state of each row is shown"]
                if why:
                    note.append("a recommendation gives its reason on the line under the table")
                if any(e[1] for e in rows):
                    note.append("an arrow marks an item grouped under the one above it")
                out += ["", f"**{', '.join(_cell(k) for k in held)}** (" + "; ".join(note) + ")", ""]
                concerned = any(e[0].get("concerns") for e in rows)
                head = ["ID", "What"] + (["Kind"] if len(held) > 1 else []) + (["State"] if states != ["current"] else []) \
                    + (["Concerns"] if concerned else []) + [_cell(label) for label in labels]
                body = []
                for item, depth, _ in rows:
                    line = ["\u21b3 " * depth + item.get("id", ""), item.get("text", "")]
                    if len(held) > 1:
                        line.append(item.get("kind", ""))
                    if states != ["current"]:
                        line.append(item.get("state", ""))
                    if concerned:
                        line.append(", ".join(str(c) for c in item.get("concerns") or []))
                    mine = {r.get("label"): r.get("text") for r in item.get("shown") or [] if isinstance(r, dict)}
                    line += [mine.get(label, "") for label in labels]
                    body.append(line)
                    lines.append(item_line(item, labels, kids_of.get(item.get('id'), [])))
                out += _table(head, body)
                lines = [x for x in lines if x]                  # 4.1 (A4): the lines of a table are printed directly under it
                if lines:
                    out += [""] + lines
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


def argument_text(value):
    """An argument's value as printed (C15): a text as it is, a number, `true` or `false`, a list joined by `, `."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return ", ".join(argument_text(v) for v in value)
    return str(value)


def arguments_line(arguments):
    """The line of section 8 that records the arguments that shaped the document (C15): `Arguments: name: value; name: value.`"""
    return "Arguments: " + "; ".join(f"{k}: {argument_text(arguments[k])}" for k in sorted(arguments)) + "."


def person_gaps_line(count):
    """The last line of section 5 (C5): how many gaps are listed under section 2 and not here."""
    return f'{count} gap(s) for a person are listed under "Needs a person".'


def module_line(data):
    g = data.get
    line = f"Module {g('library', '')} {g('version', '')}. Case {g('case') or 'none'}. Made {g('made_at') or 'time not given'}."
    sup = g("supersedes")
    return line + (f" Supersedes {sup.get('name', '')}." if isinstance(sup, dict) else "")      # C8


def render_text(data):
    """The text above the data block, from the data only (17.3, R14): `# <headline>`, the module line, then the sections of 17.3
    in order, each under its exact heading and printed even when it is empty. Ends with the heading of section 9 and a blank
    line. The same data gives the same bytes."""
    g = data.get
    out = [f"# {g('headline') or 'A phase document'}", "", module_line(data), ""]
    out += ["## 2. Needs a person", ""]
    needs = [r for r in g("for_a_person", []) if r.get("kind") != ATTENTION]
    out += _table(["Kind", "ID", "What is needed"], [[r.get("kind"), r.get("id"), with_items(r.get("text"), r.get("items"))] for r in needs]) \
        if needs else ["Nothing waits for a person."]
    noted = [r for r in g("for_a_person", []) if r.get("kind") == ATTENTION]
    if noted:
        out += ["", ATTENTION_HEADING, ""] + [attention_line(r) for r in noted]
    out += ["", "## 3. What to do", ""] + _items_section(g("items", []))
    out += ["", "## 4. Assumptions", ""]
    rows = g("assumptions", [])
    out += _table(["ID", "Assumed", "Stands for"], [[r.get("id"), r.get("text"), r.get("stands_for")] for r in rows]) \
        if rows else ["Nothing was assumed."]
    out += ["", "## 5. Gaps", ""]
    rows = g("gaps", [])
    other = [r for r in rows if r.get("for") != "person"]
    out += _table(["ID", "Gap", "What would close it", "For"], [[r.get("id"), with_items(r.get("text"), r.get("items")), r.get("closes"), r.get("for")]
                                                                  for r in other]) if other else [] if rows else ["No gap."]
    if len(other) < len(rows):                                           # C5: a gap for a person is printed once, in section 2
        out += (["", ] if other else []) + [person_gaps_line(len(rows) - len(other))]
    out += ["", "## 6. What changed since the last one", ""]
    last = g("revised_from")
    changes, proposed = g("changes", []), g("proposed", [])
    sup = g("supersedes")
    if isinstance(sup, dict):                                         # C8: it starts fresh, and says what it left out of the old one
        out.append(f"This starts fresh: it replaces {_cell(sup.get('name'))}, and nothing is compared item by item.")
        out += ["", f"{NOT_CARRIED_HEADING} {_cell(sup.get('name'))}", ""]
        rows = g("not_carried", [])
        out += _table(["Item", "What it was", "Why"], [[r.get("item"), r.get("text"), r.get("why") + (f" (by {r['by']})" if r.get("by") else "")]
                                                      for r in rows]) if rows else ["Everything that was current there is carried."]
    elif not last:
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
    for doc in g("incorporates", []) if isinstance(g("incorporates", []), list) else []:       # D10: what was not taken in from each
        rows = [r for r in g("not_taken_in", []) if r.get("from") == doc.get("sha256")]
        out += ["", f"{NOT_TAKEN_HEADING} {_cell(doc.get('name'))}", ""]
        out += _table(["Item", "What it was", "Why"], [[r.get("item"), r.get("text"), r.get("why")] for r in rows]) if rows \
            else ["Everything that was current there is taken in."]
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
    if isinstance(sup, dict):
        out += ["", f"Supersedes {_cell(sup.get('name'))}, data hash {sup.get('sha256', '')}."]
    for row in g("incorporates", []):
        out += ["", f"Incorporates {_cell(row.get('name'))}, data hash {row.get('sha256', '')}."]
    if g("arguments"):
        out += ["", arguments_line(g("arguments"))]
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
        out += ["", "Not used:", ""] + _table(["What", "Why"], [[unused_name(r), r.get("why")] for r in unused])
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
    names = set()
    for fetch in (getpass.getuser, lambda: os.uname().nodename):     # no network or process module: the machine's name is read from the OS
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
            if key in ("not_carried", "not_taken_in") and isinstance(inner, list):     # C8, D10: the old item's own words, carried
                for row in inner:
                    skip.update(_all_strings(row))
                continue
            if key == "beside" and isinstance(inner, list):          # C1: handed-in text, carried: shown as given (as printed, too)
                for row in inner:
                    skip.update(_all_strings(row))
                    if isinstance(row, dict) and isinstance(row.get("text"), str):
                        skip.add(beside_shown(row["text"]))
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


def blank_set_aside(text, skip, made_at):
    """`text` with each string of `skip` replaced by a character that joins no token, except inside the document's own `made_at` (either
    spelling), which is kept whole: the text is cut at each occurrence of it, the pieces are blanked, and `made_at` is put back (Q1)."""
    keep = [k for k in (made_at, made_at.replace("-", "").replace(":", "") if isinstance(made_at, str) else None) if isinstance(k, str) and k]
    pieces = re.split("(" + "|".join(re.escape(k) for k in sorted(keep, key=len, reverse=True)) + ")", text) if keep else [text]
    for number in range(0, len(pieces), 2):
        for string in sorted(skip, key=len, reverse=True):
            pieces[number] = pieces[number].replace(string, "\x00").replace(string.replace("|", "\\|"), "\x00")
    return "".join(pieces)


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


def _mode_problems(data, items, sha_in, folders, add):
    """C8: a document that supersedes one, and one that incorporates others: what the data alone shows."""
    sup, rev, view = data.get("supersedes"), data.get("revised_from"), "view_of" in data
    if sup is not None and isinstance(sup, dict):
        if not (_oneline(sup.get("name")) and HEX.fullmatch(sup.get("sha256", ""))):
            add("supersedes needs a name and a data hash")
        elif sup["sha256"] not in sha_in and not folders:
            add("supersedes is not among what the document was built from")
        if rev is not None:
            add("a document revises one earlier document or supersedes one, never both")
        if data.get("changes") and not view:
            add("a document that supersedes starts fresh: its changes are empty")
    seen = set()
    for number, row in enumerate(data.get("not_carried", []) if isinstance(data.get("not_carried"), list) else [], 1):
        if not isinstance(row, dict):
            continue
        label = f"not_carried row {number}"
        if not _token(row.get("item")) or row["item"] in seen:
            add(f"{label} needs the ID of an item of the superseded document, once")
        seen.add(row.get("item"))
        if not _oneline(row.get("text")):
            add(f"{label} needs the old item's text in one line")
        why = row.get("why")
        if why not in WHY_NOT_CARRIED:
            add(f"{label}: why is one of {', '.join(WHY_NOT_CARRIED)}")
        if "by" in row and not _oneline(row["by"]):
            add(f"{label}: by is one line, not empty")
        if why in BY_NEEDED and "by" not in row:
            add(f"{label}: {why} names what settled the item (by)")
        if why == "replaced" and "by" in row and row["by"] not in items:
            add(f"{label}: replaced names, in by, the ID of the new item")
    named = set()
    for number, row in enumerate(data.get("incorporates", []) if isinstance(data.get("incorporates"), list) else [], 1):
        if not isinstance(row, dict):
            continue
        label = f"incorporates row {number}"
        if not (_oneline(row.get("name")) and HEX.fullmatch(row.get("sha256", ""))):
            add(f"{label} needs a name and a data hash")
            continue
        if (row["name"], row["sha256"]) in named:
            add(f"{label} repeats a document")
        named.add((row["name"], row["sha256"]))
        if row["sha256"] in [(sup or {}).get("sha256") if isinstance(sup, dict) else None, (rev or {}).get("sha256") if isinstance(rev, dict) else None]:
            add(f"{label} names the document this one revises or supersedes")
        users = [i for i in items.values() if any(r.get("input") == row["sha256"] for r in i.get("rests_on", []))]
        if not users:
            add(f"{label}: no item rests on {_short(row['name'])}")
        for item in users:
            if not any(r.get("label") == FROM_LABEL and r.get("text") == row["name"] for r in item.get("shown") or [] if isinstance(r, dict)):
                add(f"item {_short(item.get('id'))} is taken in from {_short(row['name'])}: it carries a shown row {FROM_LABEL} naming it")
    shas = {r.get("sha256") for r in data.get("incorporates", []) if isinstance(r, dict)} if isinstance(data.get("incorporates"), list) else set()
    seen_taken = set()
    for number, row in enumerate(data.get("not_taken_in", []) if isinstance(data.get("not_taken_in"), list) else [], 1):   # D10
        if not isinstance(row, dict):
            continue
        label = f"not_taken_in row {number}"
        if row.get("from") not in shas:
            add(f"{label}: from is the data hash of an incorporated document")
        if not _token(row.get("item")) or (row.get("from"), row["item"]) in seen_taken:
            add(f"{label} needs the ID of an item of the incorporated document, once")
        seen_taken.add((row.get("from"), row.get("item")))
        if not _oneline(row.get("text")):
            add(f"{label} needs the old item's text in one line")
        if row.get("why") not in WHY_NOT_TAKEN_IN:
            add(f"{label}: why is one of {', '.join(WHY_NOT_TAKEN_IN)}")


def _concerns_under_problems(item, label, add, ids):
    """C12 and C13: `concerns` is a list of plain tokens (a `<token>:<id>` reference or a subject word), `under` a list of the IDs of
    other items of this document, and `group`, where it is an item ID, is one of `under`."""
    concerns = item.get("concerns")
    if concerns is not None:
        if not concerns:
            add(f"{label}: concerns is present only with at least one entry")
        for entry in concerns:
            if not (isinstance(entry, str) and _token(entry) and (CONCERN_WORD.fullmatch(entry) or CONCERN_REF.fullmatch(entry))):
                add(f"{label}: a concern is one token: a `<token>:<id>` reference or a subject word of letters, digits and hyphens")
        if len(set(map(str, concerns))) != len(concerns):
            add(f"{label}: concerns repeats an entry")
    under = item.get("under")
    if under is not None:
        if not under:
            add(f"{label}: under is present only with at least one ID")
        for ident in under:
            if ident == item.get("id") or ident not in ids:
                add(f"{label}: under names {_short(ident)}, which is not another item of this document")
        if len(set(map(str, under))) != len(under):
            add(f"{label}: under repeats an item")
        group = item.get("group")
        if isinstance(group, str) and group in ids and group not in under:
            add(f"{label}: group is an item ID and not one of under")


def _argument_problems(data, add):
    """C15: `arguments` is an object of names without dashes (never `case`, `made_at`, `out`, `json`, `context`) and values that are one-line
    texts, whole numbers, booleans, or lists of those."""
    args = data.get("arguments")
    if not isinstance(args, dict):
        return
    if not args:
        add("arguments is present only with at least one argument")
    for name, value in args.items():
        if not (isinstance(name, str) and ARGUMENT_NAME.fullmatch(name)) or name in NOT_ARGUMENTS:
            add(f"argument {_short(name)} is a name without dashes, and not one the hub gives (case, made_at, out, json, context)")
        values = value if isinstance(value, list) else [value]
        if isinstance(value, list) and not value:
            add(f"argument {_short(name)} is a list with something in it")
        for one in values:
            if not (isinstance(one, bool) or (isinstance(one, int)) or _oneline(one, empty=True)):
                add(f"argument {_short(name)} is a one-line text, a whole number, a boolean, or a list of those")


def _beside_problems(item, label, add, row_ids=()):
    """The rules of a `beside` row (C1): a label, a text and an input hash, and an `id` where the record has one."""
    rows = item.get("beside")
    if rows is None:
        return
    if not rows:
        add(f"{label}: beside is present only with at least one row")
    for number, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            continue
        name = row.get("label")
        if not _oneline(name) or len(name) > SHOWN_LABEL_CAP:
            add(f"{label}: beside row {number} needs a label of one to {SHOWN_LABEL_CAP} characters")
        if not _oneline(row.get("text")):
            add(f"{label}: beside row {number} needs its text in one line")
        if name == SAME_ITEM_LABEL:                      # 6.1 P3: names a row of THIS document: an id, a text, no input
            if "input" in row:
                add(f"{label}: beside row {number} ({SAME_ITEM_LABEL}) names a row of this document and has no input")
            if row.get("id") not in row_ids:
                add(f"{label}: beside row {number} ({SAME_ITEM_LABEL}) names {_short(row.get('id'))}, which is not a row of this document")
            continue
        if not HEX.fullmatch(row.get("input", "") if isinstance(row.get("input", ""), str) else ""):
            add(f"{label}: beside row {number} names its input by the 64-digit hash")
        if "id" in row and not _oneline(row["id"]):
            add(f"{label}: beside row {number}: id is one line, not empty")


def _measure_problems(item, label, add):
    measure = item.get("measure")
    if not isinstance(measure, dict):
        return
    if not _token(measure.get("id")):
        add(f"{label}: a measure's id is a plain token")
    if measure.get("kind") is not None and measure.get("kind") not in MEASURE_KINDS:
        add(f"{label}: a measure's kind is one of {', '.join(MEASURE_KINDS)}, or null")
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
        _beside_problems(item, label, add, {r.get('id') for r in data.get('proposed', []) if isinstance(r, dict)}
                         | {r.get('item') for r in data.get('changes', []) if isinstance(r, dict)})
        _measure_problems(item, label, add)
        if isinstance(item.get("group"), str):
            group_of[ident] = item["group"]
            if not _oneline(item["group"]) or len(item["group"]) > GROUP_CAP:
                add(f"{label}: group is a heading of at most {GROUP_CAP} characters or the ID of another item")
            if item["group"] == ident:
                add(f"{label} is grouped under itself")
        if "lane" in item:                                   # D6: where the item is listed in its group; not in the hash
            if not _oneline(item["lane"]) or len(item["lane"]) > LANE_CAP:
                add(f"{label}: lane is a short heading, one line of at most {LANE_CAP} characters")
            if isinstance(item.get("group"), str) and item["group"] != ident and item["group"] in {i.get("id") for i in data.get("items", [])}:
                add(f"{label}: an item grouped under another item takes that item's lane and carries none of its own")
        if "for" in item:                                    # D7: the module the item is addressed to
            _module_ok(registry, item["for"], f"{label}: for", problems)
        if "asks" in item:                                   # 5.2 H1: what it asks of that module
            if item["asks"] not in ASKS:
                add(f"{label}: asks is `change` or `attention`")
            if "for" not in item:
                add(f"{label}: asks is only for an item that is `for` a module")
        shape = registry.id_shape(data.get("library"), item.get("kind"))
        if shape is not None and not shape.fullmatch(ident):
            add(f"{label} is not of the shape of a {item.get('kind')} ID")
        rows = set()
        for rest in item.get("rests_on", []):
            if not HEX.fullmatch(rest.get("input", "")) or not _oneline(rest.get("id")) or rest.get("id") == "":
                add(f"{label}: rests_on rows are the data hash of an input and an item in it")
            if "member" in rest and not HEX.fullmatch(rest["member"]):
                add(f"{label}: a rests_on member is the 64-digit hash of the folder member the item rests on")
            if (rest.get("input"), rest.get("id"), rest.get("member")) in rows:
                add(f"{label}: rests_on names a row twice")
            rows.add((rest.get("input"), rest.get("id"), rest.get("member")))
        ids.add(ident)
    _mode_problems(data, items, sha_in, folders, add)
    _argument_problems(data, add)
    for ident, item in items.items():
        _concerns_under_problems(item, f"item {_short(ident)}", add, set(items))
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
    for kind in ("gaps", "for_a_person"):                    # E5 (b): `items`: the IDs a gap is about, each a plain token, none twice, at least one
        for row in data.get(kind, []):
            if "items" in row:
                listed_ = row["items"]
                if not (isinstance(listed_, list) and listed_ and all(_token(x) for x in listed_) and len(set(listed_)) == len(listed_)):
                    add(f"{kind} {_short(row.get('id'))}: items is a list of plain-token IDs, none twice, at least one")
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
    want = {(r["kind"], r["id"], r.get("from")): r for r in for_a_person(data)}
    have = {}
    for row in data.get("for_a_person", []):
        key = (row.get("kind"), row.get("id"), row.get("from") if row.get("kind") == ATTENTION else None)
        if key in have:
            add(f"section 2 lists {_short(key[1])} twice")
        have[key] = row
        if row.get("kind") not in NEEDS + (ATTENTION,):
            add("a row of section 2 is a gap, a proposal, a decision or something for attention")
        elif key not in want:
            add(f"a row of section 2 points at {_short(key[1])}, which is not for a person")
        if not _oneline(row.get("text")):
            add(f"a row of section 2 needs its line ({_short(key[1])})")
        elif key in want and want[key]["text"] == STALE and row["text"] != STALE:
            add(f"the row of section 2 for a stale decision says: {STALE}")
        elif row.get("kind") == ATTENTION and key in want and row.get("text") != want[key]["text"]:
            add(f"the row for attention {_short(key[1])} says what the read row says")
    for key in want:
        if key not in have:
            add(f"section 2 does not list {key[0]} {_short(key[1])}")
    for gap in data.get("gaps", []):               # E5 (b): the row of a gap for a person lists the gap's items
        row = have.get(("gap", gap.get("id"), None))
        if gap.get("for") == "person" and row is not None and row.get("items") != gap.get("items"):
            add(f"the row of section 2 for gap {_short(gap.get('id'))} lists the same items as the gap")
    for gap in data.get("gaps", []):               # C5: the row of a gap for a person holds the gap and what closes it
        row = have.get(("gap", gap.get("id"), None))
        if gap.get("for") == "person" and row is not None and isinstance(row.get("text"), str) and \
                not (_norm(gap.get("text", "")) in _norm(row["text"]) and _norm(gap.get("closes", "")) in _norm(row["text"])):
            add(f"the row of section 2 for gap {_short(gap.get('id'))} holds the gap and what would close it")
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
            name = _short(row.get("item") or row.get("id"))
            if "also" in row and not row["also"]:
                add(f"{label} of {name}: also is present only with at least one cause")
            for cause in causes_of(row):
                if cause.get("kind") == "argument":              # C15: no input, no id; it names an argument that is in `arguments`
                    if set(cause) != {"kind", "name"} or cause.get("name") not in (data.get("arguments") or {}):
                        add(f"the cause of {label[4:]} of {name} is an argument: {{kind, name}} naming one of `arguments`")
                    continue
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
        elif row["kind"] == "decision" and row["effect"] in ("proposed", "rejected", "none-for-this-module", "noted"):
            add(f"a read row of a decision has the effect {row['effect']}, which is a lesson's (E1)")
        elif (row["effect"] == "noted") != ("from" in row and "text" in row) or (("from" in row) != ("text" in row)):
            add(f"the read row {_short(row.get('id'))}: `from` (the sending module) and `text` come together, and only with the effect noted (5.2 H1)")
        elif row["effect"] == "noted" and not (_oneline(row["from"]) and _oneline(row["text"])):
            add(f"the read row {_short(row.get('id'))}: from and text are one line")
        elif "under" in row and not (row["kind"] == "decision" and set(row["under"]) == {"entry", "level"}
                                     and _oneline(row["under"].get("entry")) and _oneline(row["under"].get("level"))):
            add(f"the read row {_short(row.get('id'))}: `under` is {{entry, level}} and only a decision has it (revision 6)")
    for row in data.get("unused", []):
        if not _oneline(row.get("name")) or not _oneline(row.get("why")) or row.get("role", "earlier") != "earlier":
            add("an unused row is {name, why, fault} and may carry role: earlier, and count with names")
        if ("count" in row) != ("names" in row):
            add(f"unused {_short(row.get('name'))}: count and names come together (E5)")
        elif "count" in row:
            names = row["names"]
            if not (isinstance(names, list) and names and all(_oneline(x) for x in names) and row["count"] >= len(names)
                    and len(names) == min(row["count"], NAMES_SHOWN)):
                add(f"unused {_short(row.get('name'))}: names are the first {NAMES_SHOWN} names (all of them when fewer) and count is the total (E5)")
    return problems


HEADINGS = ("## 2. Needs a person", "## 3. What to do", "## 4. Assumptions", "## 5. Gaps", "## 6. What changed since the last one",
            "## 7. Asked of other modules", "## 8. What it was built from", "## 9. Data")
_COUNT_LINE = re.compile(r'[0-9]+ gap\(s\) for a person are listed under "Needs a person"\.')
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
        changed = lines[at[4] + 1:at[5]]
        found += _not_carried_problems(data, changed)
        found += _not_taken_problems(data, changed)
        found += _proposal_problems(data, work, _without_not_carried(changed))
        found += _gap_problems(data, lines[at[3] + 1:at[4]])
        found += _attention_problems(data, lines[at[0] + 1:at[1]])
        found += _listing_problems(data, "\n".join(lines[at[0] + 1:at[1]]), "\n".join(lines[at[3] + 1:at[4]]), "\n".join(lines[at[6] + 1:at[7]]))
        found += _line_problems(data.get("items", []), work)
        found += _lane_problems(data.get("items", []), work)
        flat = _norm("\n".join(work))
        gone_ = proposal_kid_ids(data.get("items", []))
        for item in data.get("items", []):
            if item.get("id") in gone_:
                continue
            for row in item.get("shown") or []:
                if isinstance(row, dict) and not (_norm(row.get("text", "")) in flat and _norm(row.get("label", "")) in flat):
                    found.append(f"the shown row {_short(row.get('label'))} of {_short(item.get('id'))} is not in the text")
        for item in data.get("items", []):               # C12: the concerns are the `Concerns` cell of the item's row
            if item.get("concerns") and item.get("id") not in gone_:
                row_ = _row_at(work, item.get("id"))
                if row_ is None or ", ".join(map(str, item["concerns"])) not in _cells(work[row_]):
                    found.append(f"the concerns of {_short(item.get('id'))} are not the cell `Concerns` of its row")
        built_ = lines[at[6] + 1:at[7]]
        if bool(data.get("arguments")) != any(x.startswith("Arguments: ") for x in built_) or \
                (data.get("arguments") and arguments_line(data["arguments"]) not in built_):
            found.append("`What it was built from` records the arguments as the line `Arguments: name: value; ...`, exactly when there are any")
        scan = "\n".join(lines[:at[6]])
        for string in sorted(skip, key=len, reverse=True):
            scan = scan.replace(string, "\x00").replace(string.replace("|", "\\|"), "\x00")
        hashes = {v for v in _all_strings(data) if HEX.fullmatch(v)}
        for token in _HEXRUN.findall(scan):
            if len(token) >= 32 or any(h.startswith(token.lower()) for h in hashes):
                found.append("a hash or a hash prefix is printed above section 8")
                break
    return found


FIXED_COLUMNS = ("ID", "What", "Kind", "State", "Concerns")


def _header_of(work, row):
    """The cells of the header of the table that the row at index `row` of `work` is in, or None."""
    for n in range(row, -1, -1):
        cells = _cells(work[n])
        if cells[:2] == ["ID", "What"]:
            return cells
        if not cells and not work[n].strip():
            continue
    return None


def _line_problems(items, work):
    """C1, D11: a table has at most four columns of `shown` labels; every `shown` row of an item is a cell of its row or a part of the line
    `<ID>: ...` under the table; the line of an item that has `beside` rows or is a recommendation ends with `Why: <because>` and the
    beside rows exactly as `item_line` prints them, and what comes before is `shown` rows of the item."""
    found = []
    for line in work:
        cells = _cells(line)
        if cells[:2] == ["ID", "What"] and len([c for c in cells if c not in FIXED_COLUMNS]) > COLUMNS:
            found.append(f"a table has more than {COLUMNS} columns of `shown` labels: the rest go on the line under the table")
    kids = {}
    for part in ([i for i in items if i.get("legend") is not True], [i for i in items if i.get("legend") is True]):
        kids.update(proposal_kids(part))
    gone = {k.get("id") for ks in kids.values() for k in ks}
    for item in items:
        ident = item.get("id")
        if ident in gone:
            continue                                         # 4.1 (A5): a proposed child is no row; its parent's line names it
        tail = []
        if item.get("recommended") is True:
            tail.append(f"Why: {item.get('because', '')}")
        tail += [beside_part(r) for r in item.get("beside") or [] if isinstance(r, dict)]
        base = list(tail)
        if kids.get(ident):
            tail.append("Proposals: " + ", ".join(proposal_words(k) for k in kids[ident]))
        shown = [f"{r.get('label', '')}: {r.get('text', '')}" for r in item.get("shown") or [] if isinstance(r, dict)]
        at_ = _row_at(work, ident)
        end_ = next((n for n in range((at_ or 0) + 1, len(work)) if work[n].startswith("*") or work[n] == LEGEND_HEADING), len(work)) \
            if at_ is not None else len(work)
        lines = [x for x in work[(at_ + 1 if at_ is not None else 0):end_] if x.startswith(f"{ident}: ") and not x.startswith("|")]   # 4.1 (A4)
        if tail:
            ends = ["; ".join(tail)]
            if kids.get(ident):                                # 5.2 H3: a line of 5.1, with the bare IDs, is still read
                ends.append("; ".join([*base, "Proposals: " + ", ".join(str(k.get("id")) for k in kids[ident])]))
            good = [x for end in ends for x in lines if x.endswith(end) and _is_run(x[len(f"{ident}: "):len(x) - len(end)], shown)]
            if not good:
                found.append(f"{_short(ident)} has beside rows, proposals or is a recommendation and `What to do` has no line `ID: label: text; ...` for it directly under its table")
            else:
                lines = good
        row = _row_at(work, ident)
        header = _header_of(work, row) if row is not None else None
        for entry in item.get("shown") or []:
            if not isinstance(entry, dict) or row is None:
                continue
            cells = _cells(work[row])
            col = header.index(entry.get("label")) if header and entry.get("label") in header else None
            if col is not None and col < len(cells) and cells[col] == entry.get("text"):
                continue
            if header is None and entry.get("text") in cells:      # a table whose header is not `| ID | What |`: the layout is the module's own
                continue
            if not any(f"{entry.get('label', '')}: {entry.get('text', '')}" in x for x in lines):
                found.append(f"the shown row {_short(entry.get('label'))} of {_short(ident)} is neither a column of its table nor on the line under it")
    return found


def _is_run(prefix, shown):
    """Whether `prefix` (the text between `<ID>: ` and the tail of a line) is some of `shown`, in order, joined by `; ` and ending with `; `."""
    rest = prefix
    for piece in shown:
        if rest and rest.startswith(piece + "; "):
            rest = rest[len(piece) + 2:]
    return rest == ""


def _lane_problems(items, work):
    """D6: each lane is printed as a line `*<lane>*`, and an item with a lane is under the last such line before it (an item with no lane is
    not under one); the markers of a group (`**heading**`) and of the legend end a lane."""
    found = []
    lanes = {i["lane"] for i in items if isinstance(i.get("lane"), str)}
    heads = {i["group"] for i in items if isinstance(i.get("group"), str) and i["group"] not in {x.get("id") for x in items}}
    marks = [(n, line) for n, line in enumerate(work) if (line.startswith("*") and line.endswith("*") and line[1:-1] in lanes and not line.startswith("**"))
             or (line.startswith("**") and line.endswith("**") and line[2:-2] in heads) or line == LEGEND_HEADING]
    for item in items:
        group = item.get("group")
        if isinstance(group, str) and group in {x.get("id") for x in items}:
            continue                                         # a child is in the lane of its parent
        row = _row_at(work, item.get("id"))
        if row is None:
            continue
        before = [m for m in marks if m[0] < row]
        mark = before[-1][1] if before else None
        is_lane = mark is not None and mark.startswith("*") and not mark.startswith("**")
        if isinstance(item.get("lane"), str):
            if not (is_lane and mark[1:-1] == item["lane"]):
                found.append(f"the item {_short(item.get('id'))} is not listed under its lane, the line `*{_short(item['lane'])}*`")
        elif is_lane:
            found.append(f"the item {_short(item.get('id'))} has no lane and is listed under one")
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


def _without_not_carried(changed):
    """The lines of section 6 with the blocks of `### Not carried from ...` and `### Not taken in from ...` left blank: their rows are old
    items, not changes or proposals."""
    out, inside = [], False
    for line in changed:
        if line.startswith(NOT_CARRIED_HEADING) or line.startswith(NOT_TAKEN_HEADING):
            inside = True
        elif line.startswith("### "):
            inside = False
        out.append("" if inside else line)
    return out


def _not_carried_problems(data, changed):
    """C8: a document that supersedes prints `### Not carried from <name>` once, with a row for each item of `not_carried`; any other
    document does not print it."""
    found = []
    sup = data.get("supersedes")
    marks = [n for n, line in enumerate(changed) if line.startswith(NOT_CARRIED_HEADING)]
    if not isinstance(sup, dict):
        return [f"`{NOT_CARRIED_HEADING}` is printed only by a document that supersedes one"] if marks else []
    if len(marks) != 1 or changed[marks[0]] != f"{NOT_CARRIED_HEADING} {sup.get('name')}":
        return [f"`{NOT_CARRIED_HEADING} <name>` is printed once in `What changed` by a document that supersedes one"]
    block = changed[marks[0] + 1:]
    end = next((n for n, line in enumerate(block) if line.startswith("### ")), len(block))
    for row in data.get("not_carried", []):
        if _row_at(block[:end], row.get("item")) is None:
            found.append(f"{_short(row.get('item'))} is not carried and is not a row under `{NOT_CARRIED_HEADING}`")
    return found


def _not_taken_problems(data, changed):
    """D10: a document that incorporates others prints `### Not taken in from <name>` once for each, with a row for each of its
    `not_taken_in` rows; any other document does not print it."""
    marks = [(n, line) for n, line in enumerate(changed) if line.startswith(NOT_TAKEN_HEADING)]
    docs = [d for d in data.get("incorporates", []) if isinstance(d, dict)] if isinstance(data.get("incorporates"), list) else []
    want = [f"{NOT_TAKEN_HEADING} {d.get('name')}" for d in docs]
    if [line for _, line in marks] != want:
        return [f"`{NOT_TAKEN_HEADING} <name>` is printed once in `What changed` for each incorporated document, and not otherwise"]
    found = []
    for (n, _), doc in zip(marks, docs):
        block = changed[n + 1:]
        block = block[:next((k for k, line in enumerate(block) if line.startswith("### ")), len(block))]
        for row in data.get("not_taken_in", []):
            if row.get("from") == doc.get("sha256") and _row_at(block, row.get("item")) is None:
                found.append(f"{_short(row.get('item'))} was not taken in and is not a row under `{NOT_TAKEN_HEADING} {_short(doc.get('name'))}`")
    return found


def _listing_problems(data, need, gaps, built):
    """E5: a row that lists IDs prints them after its text (`<text>: M-01, M-02`), in section 2 for a row of `for_a_person` and in section 5 for a
    gap that is not for a person; an `unused` row for several inputs prints how many and the first names (section 8)."""
    found = []
    for row in data.get("for_a_person", []):
        if isinstance(row.get("items"), list) and _norm(with_items(row.get("text"), row["items"])) not in _norm(need):
            found.append(f"the row of section 2 for {_short(row.get('id'))} does not print its items after its text")
    for gap in data.get("gaps", []):
        if gap.get("for") != "person" and isinstance(gap.get("items"), list) and _norm(with_items(gap.get("text"), gap["items"])) not in _norm(gaps):
            found.append(f"gap {_short(gap.get('id'))} does not print its items after its text")
    for row in data.get("unused", []):
        if "count" in row and _norm(unused_name(row)) not in _norm(built):
            found.append(f"the unused row {_short(row.get('name'))} does not print its count and its names")
    return found


def _attention_problems(data, section):
    """5.2 H1: what asks only for attention is the last of section 2, under `### For your attention`, one line each (the sending module, the
    item's ID, its text); the heading is there exactly when there is such a row, and the rows of the table are never these."""
    rows = [r for r in data.get("for_a_person", []) if r.get("kind") == ATTENTION]
    marks = [n for n, line in enumerate(section) if line == ATTENTION_HEADING]
    if len(marks) > 1 or bool(marks) != bool(rows):
        return [f"`{ATTENTION_HEADING}` is printed once when something asks for attention, and not otherwise"]
    found = []
    if rows:
        tail = [x for x in section[marks[0] + 1:] if x != ""]
        if tail != [attention_line(r) for r in rows]:
            found.append(f"under `{ATTENTION_HEADING}` there is one line for each row for attention, `<module> <ID>: <text>`, in the order of `for_a_person`, and nothing else")
    return found


def _gap_problems(data, section):
    """C5: a gap is printed once. The gaps for a person are not rows of section 5; the line saying how many are listed under section 2 is
    there when there are any, and only then."""
    found = []
    person = [g for g in data.get("gaps", []) if g.get("for") == "person"]
    for gap in person:
        if _row_at(section, gap.get("id")) is not None:
            found.append(f"gap {_short(gap.get('id'))} is for a person: it is printed under `Needs a person` and not again in `Gaps`")
    line = person_gaps_line(len(person))
    counts = [x for x in section if _COUNT_LINE.fullmatch(x)]
    if counts != ([line] if person else []):
        found.append("the last line of `Gaps` says how many gaps for a person are listed under `Needs a person`, exactly when there are any")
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
    for kind in sorted({(data.get("library"), i.get("kind")) for i in data.get("items", []) if i.get("legend") is not True}, key=str):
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
        above = blank_set_aside(above, skip, data.get("made_at"))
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
    # one row for each input, and nothing else. An answer is recorded as `answer-<asked id>.json` whether it was handed in (a file of any
    # name) or asked for directly (no file): a row of an answer matches an input of kind answer by its hash, whatever the file was called (D9)
    answer_name = {f"answer-{a}.json" for a in asked}
    rows = {phasedoc_key(r) for r in data.get("built_from", [])}
    row_answers = {r.get("sha256") for r in data.get("built_from", []) if r.get("kind") == "answer"}
    for r in loaded.built_from():
        if phasedoc_key(r) not in rows and not (r.get("kind") == "answer" and r.get("sha256") in row_answers):
            add(f"the input {_short(r['name'])} has no row in built_from")
    have = {phasedoc_key(r) for r in loaded.built_from()}
    handed = {r.get("sha256") for r in loaded.built_from() if r.get("kind") == "answer"}
    got = {(a.get("asked"), a.get("input")) for a in data.get("answers", [])}
    for r in data.get("built_from", []):
        if r.get("kind") == "answer" and r.get("name") in answer_name:
            if (r["name"][len("answer-"):-len(".json")], r.get("sha256")) not in got:
                add(f"built_from names {_short(r.get('name'))}, an answer to a question, and `answers` has no row for it")
        elif phasedoc_key(r) not in have and not (r.get("kind") == "answer" and r.get("sha256") in handed):
            add(f"built_from names {_short(r.get('name'))}, which is no input handed in")
    # the earlier document
    incorporated = {r.get("sha256") for r in data.get("incorporates", []) if isinstance(r, dict)} \
        if isinstance(data.get("incorporates"), list) else set()
    docs = [d for d in loaded.documents_of(token, registry) if d[0].sha256 not in incorporated]      # D10: an incorporated plan is never revised_from
    last = data.get("revised_from")
    sup = data.get("supersedes")
    old = None
    superseded, others = None, docs[1:]
    if isinstance(sup, dict):                              # C8: the superseded document is read, not revised; the others are earlier
        hit = [d for d in docs if (d[0].sha256, d[0].name) == (sup.get("sha256"), sup.get("name"))]
        if not hit:
            add("supersedes is not a document of this module among the inputs")
        else:
            superseded, others = hit[0], [d for d in docs if d is not hit[0]]
    elif docs and last is None:
        add("an earlier document of this module is among the inputs but revised_from is null")
    elif docs:
        if (last["sha256"], last["name"]) != (docs[0][0].sha256, docs[0][0].name):
            add("revised_from is not the newest document of this module among the inputs")
        else:
            old = docs[0][1]
    elif last is not None:
        add("revised_from is not a document of this module among the inputs")
    for earlier in ([old] if old is not None else []) + ([superseded[1]] if superseded is not None else []):         # E10: a document of another case
        if isinstance(data.get("case"), str) and isinstance(earlier.get("case"), str) and data["case"] != earlier["case"] \
                and not any(g.get("for") == "hub" for g in data.get("gaps", [])):
            notes.append(f"{WRONG_CASE}, and no gap for the hub says so")
    named = {}
    for r in data.get("unused", []):
        named.setdefault(r.get("name"), []).append(r)

    grouped = [r for r in data.get("unused", []) if isinstance(r.get("names"), list) and isinstance(r.get("count"), int)]

    def listed(name, fault, label, role=None):
        rows_ = [r for r in named.get(name, []) if bool(r.get("fault")) == fault and (role is None or r.get("role") == role)]
        rows_ += [r for r in grouped if bool(r.get("fault")) == fault and (role is None or r.get("role") == role)       # E5 (a): one row for
                  and (name in r["names"] or r["count"] > len(r["names"]))]                                                 # several inputs
        if not rows_:
            add(f"{_short(name)} ({label}) is not listed under unused with fault: {str(fault).lower()}")

    lessons = _lessons_for(token, every, registry)                    # E1: the items of other documents addressed to this module

    beside_inputs = {r.get("input") for it in data.get("items", []) for r in it.get("beside") or [] if isinstance(r, dict)}
    for inp, _ in others:
        listed(inp.rel, False, "an earlier document", "earlier")
    for i in every:
        if i.kind == "unused" or i.edited_text or (i.kind == "folder" and i.fault):
            listed(i.rel, True, "it could not be used, or was cut, or was edited by hand")
        if i.kind == "record":
            schema, value = i.value.get("schema"), i.value
            if schema == "phase-outcome/1" and token != "eval" and i.sha256 not in beside_inputs and not view:
                listed(i.rel, False, "an outcome goes to EVAL")
            about = value.get("about") if isinstance(value.get("about"), dict) else {}
            if schema == "phase-decision/1" and (about.get("library") == token or _lesson_hit(lessons, about)):
                from . import records as records_module
                found_ = records_module.problems(value)
                if found_:                                                   # 6.1 P6: not asked of `counts`: unused with fault: true and the problem; no read row
                    listed(i.rel, True, "a decision that is not well formed")
                    if any(r.get("kind") == "decision" and r.get("id") == value.get("id") for r in data.get("read", [])):
                        add(f"the decision {_short(value.get('id'))} is not well formed and has a read row")
                else:
                    said_ = delegation_of(data, value, lessons, token, every)
                    if not said_["counts"]:
                        listed(i.rel, False, "a decision that counts for nothing")        # 6.1 P5: the reason `counts` gave, word for word
                        if not any(r.get("why") == "counts for nothing: " + said_["reason"] for r in named.get(i.rel, []) if not r.get("fault")):
                            add(f"{_short(i.rel)} counts for nothing and its unused row does not carry the reason: {said_['reason']}")
    # a proposal or a decision whose ID is empty or not a plain token is reported and not used (C10); an ID that two records hold is
    # used by neither
    seen = {}
    for i in every:
        if i.kind == "record" and i.value.get("schema") in ("phase-proposal/1", "phase-decision/1"):
            if not _token(i.value.get("id")):
                listed(i.rel, True, "its ID is empty or not a plain token")
            else:
                seen.setdefault(i.value["id"], []).append(i)
    for ident, holders in seen.items():
        if len(holders) > 1:
            for i in holders:
                listed(i.rel, False, "its ID is also another record's")
    # decisions among the inputs have a row under read
    rows_read = {(r.get("kind"), r.get("id")) for r in data.get("read", [])}
    for i in every:
        if i.kind == "record" and i.value.get("schema") == "phase-decision/1" and _token(i.value.get("id")):
            about = i.value.get("about") if isinstance(i.value.get("about"), dict) else {}
            from . import records as records_module
            if records_module.problems(i.value):                              # 6.1 P6: no read row (handled above)
                continue
            if (about.get("library") == token or _lesson_hit(lessons, about)) and len(seen.get(i.value["id"], [])) == 1 \
                    and ("decision", i.value["id"]) not in rows_read:
                add(f"the decision {_short(i.value['id'])} is not under read")
            elif (about.get("library") == token or _lesson_hit(lessons, about)) and len(seen.get(i.value["id"], [])) == 1 and not view:
                said = delegation_of(data, i.value, lessons, token, every)                       # revision 6: a decision that counts is not read as counting for nothing
                row = next(r for r in data.get("read", []) if r.get("kind") == "decision" and r.get("id") == i.value["id"])
                if said["counts"] == (row.get("effect") == "counts-for-nothing"):
                    add(f"the decision {_short(i.value['id'])} " + ("counts and is read as counting for nothing" if said["counts"]
                                                                  else "counts for nothing and is not read so"))
                want = {"entry": said["entry"]["id"], "level": said["level"]} if said["entry"] else None
                if row.get("under") != want:
                    add(f"the read row of the decision {_short(i.value['id'])} " + ("carries `under`, the entry and the level, exactly when the decision counts under an entry"))
    if not view:
        _lesson_problems(data, token, registry, lessons, every, add)                 # E1: each lesson addressed to this module is under read
    # what each item rests on
    held = loaded.ids_by_hash()
    carried = {i.get("id"): i for i in old.get("items", [])} if old else {}
    items = {i.get("id"): i for i in data.get("items", [])}
    opaque_noted = []
    opaque = {h for i in every if i.kind == "folder" for _, h in i.files if h not in held}      # 5.2 H4: a file of a folder that is no record or document
    for item in data.get("items", []):
        for rest in item.get("rests_on", []):
            key, ident = rest.get("input"), rest.get("id")
            member = rest.get("member")
            if member is not None and key in held:           # D8: `input` is the folder, `member` a record of it that holds the ID
                folder = by_hash.get(key)
                if folder is None or folder.kind != "folder" or member not in {h for _, h in folder.files}:
                    add(f"item {_short(item.get('id'))} rests on a member that is not a record of the folder its input names")
                elif member in opaque:                       # 5.2 H4: a file this checker cannot read: only that the folder holds it is checked
                    if not opaque_noted:
                        notes.append(OPAQUE_NOTE)
                        opaque_noted.append(True)
                    continue
                elif ident not in held.get(member, set()):
                    add(f"item {_short(item.get('id'))} rests on {_short(ident)}, which the member it names does not hold")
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
    if superseded is not None:                          # C8: not_carried is exactly the current items of the old document nothing rests on
        rested = {r.get("id") for i in data.get("items", []) for r in i.get("rests_on", []) if r.get("input") == sup.get("sha256")}
        want = {i.get("id"): i for i in superseded[1].get("items", []) if i.get("state") == "current" and i.get("legend") is not True
                and i.get("id") not in rested and i.get("id") not in items}                  # E7: the same ID again is carried, hash or no hash
        have = {r.get("item"): r for r in data.get("not_carried", [])}
        for ident in sorted(want, key=str):
            if ident not in have:
                add(f"{_short(ident)} was current in the superseded document and nothing rests on it: not_carried has no row for it")
            elif have[ident].get("text") != want[ident].get("text"):
                add(f"the text of not_carried {_short(ident)} is the old item's text")
        for ident in sorted(have, key=str):
            if ident not in want:
                add(f"not_carried holds {_short(ident)}, which is not a current item of the superseded document that nothing rests on"
                    + (" and that does not appear again under the same ID" if ident in items else ""))
        every_id = set().union(*held.values()) if held else set()
        for row in data.get("not_carried", []):
            if row.get("why") in ("done-by-record", "superseded-by-decision") and row.get("by") not in every_id:
                add(f"not_carried {_short(row.get('item'))} names, in by, a record or decision that was not handed in")
    for row in data.get("incorporates", []):            # C8: an incorporated document was handed in (or is carried from revised_from)
        hit = by_hash.get(row.get("sha256"))
        if hit is not None:
            if hit.kind != "document" or hit.name != row.get("name"):
                add(f"incorporates names {_short(row.get('name'))}, which is not the phase document handed in with that name and hash")
        elif old is None or row not in old.get("incorporates", []):
            add(f"incorporates names {_short(row.get('name'))}, which was never handed in (and is not carried from revised_from)")
        if hit is not None and hit.kind == "document":     # D10: it is built from and used, never `unused`; not_taken_in is exactly what nothing rests on
            if any(r.get("name") == hit.name and r.get("role") == "earlier" for r in data.get("unused", [])):
                add(f"{_short(hit.name)} is incorporated: it is not listed under unused")
            rested_ = {r.get("id") for i in data.get("items", []) for r in i.get("rests_on", []) if r.get("input") == row.get("sha256")}
            want_ = {i.get("id"): i for i in hit.value.get("items", []) if i.get("state") == "current" and i.get("legend") is not True
                     and i.get("id") not in rested_}
            have_ = {r.get("item"): r for r in data.get("not_taken_in", []) if r.get("from") == row.get("sha256")}
            for ident in sorted(want_, key=str):
                if ident not in have_:
                    add(f"{_short(ident)} is current in {_short(row.get('name'))} and nothing rests on it: not_taken_in has no row for it")
                elif have_[ident].get("text") != want_[ident].get("text"):
                    add(f"the text of not_taken_in {_short(ident)} is the old item's text")
            for ident in sorted(have_, key=str):
                if ident not in want_:
                    add(f"not_taken_in holds {_short(ident)}, which is not a current item of {_short(row.get('name'))} that nothing rests on")
    for item in data.get("items", []):                  # C1: what a `beside` row names was handed in (or is carried from `revised_from`)
        for row in item.get("beside") or []:
            if row.get("label") == SAME_ITEM_LABEL:                     # 6.1 P3: a row of this document, checked with the document
                continue
            key, ident = row.get("input"), row.get("id")
            if key in held:
                if ident is not None and ident not in held[key]:
                    add(f"item {_short(item.get('id'))} has a beside row for {_short(ident)}, which its input does not hold")
            elif key in {r.get("sha256") for r in data.get("built_from", []) if r.get("kind") == "answer"}:
                pass                                        # D9 (4.1): an answer asked for directly is named by its row of built_from
            elif old is None or row not in carried.get(item.get("id"), {}).get("beside", []):
                add(f"item {_short(item.get('id'))} has a beside row whose input was never handed in")
    if old is not None and not view:
        problems += verify_changes(old, data, data.get("changes", []))
    # the causes
    decided = [a.value for a in every if a.kind == "record" and a.value.get("schema") == "phase-decision/1" and isinstance(a.value.get("about"), dict)]

    def accepted(item_id, wanted):
        """Whether a decision that COUNTS (a person's, or a delegate's under an entry that allows it) accepts the item, or accepts or rejects the
        lesson `wanted` that the item was made from (E1 (c), revision 6)."""
        for rec in decided:
            same = rec["about"].get("item")
            if same == item_id and rec.get("decision") == "accept" and rec["about"].get("library") == token \
                    and delegation_of(data, rec, lessons, token, every, item_id)["counts"]:
                return True
            if same == wanted and rec.get("decision") in ("accept", "reject") and _lesson_hit(lessons, rec["about"]) \
                    and delegation_of(data, rec, lessons, token, every, item_id)["counts"]:
                return True
        return False
    for table, rows_ in (("changes", [] if view else data.get("changes", [])), ("proposed", data.get("proposed", []))):
        for row in rows_:
            item_id = row.get("item") or row.get("id")
            name = _short(item_id)
            for cause in causes_of(row):
                if cause.get("kind") == "argument":
                    continue
                holders = _holders(by_hash, cause.get("input"))
                if not holders and cause.get("input") in opaque:          # 5.2 H4: the file of a folder this checker cannot read
                    if not opaque_noted:
                        notes.append(OPAQUE_NOTE)
                        opaque_noted.append(True)
                    continue
                if not holders:
                    if not (table == "proposed" and old is not None and row in old.get("proposed", [])):
                        add(f"the cause of {name} is not among the inputs")
                    continue
                wanted = cause.get("id")
                kind = cause.get("kind")
                applied = table == "changes"
                if kind == "upstream-item":
                    hit = [h for h in holders if h.kind == "document" and wanted in {u.get("id") for u in h.value.get("items", [])}]
                    gone = [u for h in holders if h.kind == "document" for u in h.value.get("items", []) if u.get("id") == wanted]
                    rested = {r.get("id") for r in carried.get(item_id, {}).get("rests_on", [])} | \
                        {r.get("id") for r in (items.get(item_id) or {}).get("rests_on", [])}
                    if row.get("change") == "retired" and gone and all(u.get("state") == "retired" for u in gone):
                        if wanted not in rested:                  # C14: a retired upstream item is the cause of a retirement, if it rests on it
                            add(f"{name} is retired for {_short(wanted)}, which it never rested on")
                    elif row.get("change") == "retired" and applied:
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
                        if (about.get("item") != item_id or about.get("library") != token) and not _lesson_hit(lessons, about):
                            add(f"the decision cited for {name} is about another item")
                        said = delegation_of(data, recs[0], lessons, token, every, item_id)
                        if applied and not said["counts"]:
                            add(f"{name} follows a decision that does not count: " + said["reason"])
                        elif applied and said["entry"] is not None:                       # revision 6: the list and the entry are named beside the decision
                            held_ = recs[0].get("under") if isinstance(recs[0].get("under"), dict) else {}
                            if not any(isinstance(c, dict) and c.get("kind") == "record" and c.get("input") == held_.get("actions_sha256")
                                       and c.get("id") == said["entry"]["id"] for c in row.get("also") or []):
                                add(f"{name} follows a decision made under {_short(said['entry']['id'])}: `also` names the list and the entry")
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
                    if any(it.get("id") == wanted and inp.sha256 == cause.get("input") and asks_of(it) == "attention" for inp, it, _ in lessons):
                        add(f"{name} is made from a lesson that asks only for attention: nothing is proposed or changed from it (5.2 H1)")
                    if not any(wanted in _lesson_ids(h) for h in holders) and not any(
                            h.sha256 == inp.sha256 and wanted == it.get("id") for h in holders for inp, it, _ in lessons):
                        add(f"the lesson cited for {name} is not in its input")
                    if applied and not accepted(item_id, wanted):
                        add(f"{name} changed on a lesson with no decision that counts among the inputs: a judgement is only proposed")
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
                        found = [h for h in found if wanted in inputs_module.row_ids(h.value, registry)]
                    if not found:
                        add(f"the cause of {name} names a record its input does not hold ({kind})")
                    elif kind != "ledger-row":
                        own = found[0].value.get("id")
                        if (wanted or None) != (own if isinstance(own, str) else None) and not (
                                kind == "record" and found[0].value.get("schema") == "hub-actions/1"
                                and wanted in inputs_module.row_ids(found[0].value, registry)):             # revision 6: an entry of a list
                            add(f"the cause of {name} names {_short(wanted)}: a {kind} cause names the record's own id, or none where it has none")
    return problems, notes


def phasedoc_key(row):
    return (row.get("name"), row.get("kind"), row.get("sha256"), row.get("members"), row.get("view_of"))


def _holders(by_hash, key):
    found = by_hash.get(key)
    if found is None:
        return []
    return [found, *found.children]


def _token_of(registry, word):
    module = registry.find(word) if isinstance(word, str) else None
    return module["token"] if module else word


def _lessons_for(token, every, registry):
    """E1 (a): [(input, item, the document's library token)] for every item of a handed-in phase document of ANOTHER module that carries `for` = this
    module's token (or an alias), whatever the item's state: a lesson addressed to this module."""
    found = []
    for inp in every:
        if inp.kind == "document" and isinstance(inp.value, dict):
            lib = _token_of(registry, inp.value.get("library"))
            if lib != token:
                found += [(inp, it, lib) for it in inp.value.get("items", [])
                          if isinstance(it, dict) and isinstance(it.get("for"), str) and _token_of(registry, it["for"]) == token]
    return found


def asks_of(item):
    """5.2 H1: what an item that is `for` a module asks of it: `change`, or `attention` (also where it says nothing, or something else:
    nothing is put up for a decision that was not marked as a change)."""
    return "change" if item.get("asks") == "change" else "attention"


def _lesson_hit(lessons, about):
    """E1 (c): whether a decision's `about` names a lesson item addressed to this module (its library and its ID)."""
    return any(about.get("library") == lib and about.get("item") == it.get("id") for _, it, lib in lessons)


def _lesson_of(lessons, about):
    """The lesson item a decision's `about` names, or None."""
    return next((it for _, it, lib in lessons if about.get("library") == lib and about.get("item") == it.get("id")), None)


def lesson_concerns(lesson, token, known):
    """P1 (1): the IDs, in the order the lesson names them and none twice, of the entries `<token>:<ID>` of a lesson's `concerns` that name an item of the
    receiving module known to it (`known`: a set of item IDs of its document, or of the earlier document it carries from)."""
    found = []
    for entry in lesson.get("concerns") or []:
        if isinstance(entry, str) and ":" in entry:
            head, ident = entry.split(":", 1)
            if head == token and ident in known and ident not in found:
                found.append(ident)
    return found


def _known_items(data, token, every):
    """{ID: kind} of the items of this document and of the documents of this module among the inputs (the one it carries from)."""
    known = {}
    for inp in every:
        if inp.kind == "document" and isinstance(inp.value, dict) and _token_of(registry_default(), inp.value.get("library")) == token:
            known.update({i.get("id"): i.get("kind") for i in inp.value.get("items", []) if isinstance(i, dict)})
    known.update({i.get("id"): i.get("kind") for i in data.get("items", []) if isinstance(i, dict)})
    return known


def registry_default():
    from . import registry as registry_module
    return registry_module.default()


def _concerned_items(data, rec, lessons, token, every):
    """The IDs of the EXISTING items the row a decision is about concerns (revision 6, patch 1, P1). For a decision about an item of this module, that
    item. For a decision about a lesson: (1) each entry `<token>:<ID>` of the lesson's `concerns` that names an item of this document (or of the earlier
    document it carries from); failing that (2) the item of this module's row the lesson became (the `changes` row the decision caused, or the
    `proposed` row of the lesson). None found: `[]`, and the kind of the item is not known."""
    about = rec.get("about") if isinstance(rec.get("about"), dict) else {}
    known = _known_items(data, token, every)
    if about.get("library") == token:
        return [about["item"]] if about.get("item") in known else []
    lesson = _lesson_of(lessons, about)
    if lesson is None:
        return []
    found = lesson_concerns(lesson, token, known)
    if found:
        return found
    for row in data.get("changes", []):
        if any(c.get("kind") == "decision" and c.get("id") == rec.get("id") for c in [row.get("cause"), *(row.get("also") or [])] if isinstance(c, dict)):
            return [row["item"]] if row.get("item") in known else []
    for row in data.get("proposed", []):
        if any(c.get("kind") == "lesson" and c.get("id") == lesson.get("id") for c in [row.get("cause"), *(row.get("also") or [])] if isinstance(c, dict)):
            ident = row.get("item") or row.get("id")
            return [ident] if ident in known else []
    return []


def delegation_of(data, rec, lessons, token, every, item_id=None):
    """records.delegation for a decision read by a document: the kinds of the items the row concerns (P1) come from the document, the change word from
    the lesson's `Change` row. `item_id` is accepted and ignored: the items are found as P1 says. A fresh import: the spine's records module holds the rule."""
    from . import records
    known = _known_items(data, token, every)
    kinds = [known[i] for i in _concerned_items(data, rec, lessons, token, every) if isinstance(known.get(i), str)]
    about = rec.get("about") if isinstance(rec.get("about"), dict) else {}
    lesson = _lesson_of(lessons, about)
    change = next((r.get("text") for r in (lesson or {}).get("shown", []) if isinstance(r, dict) and r.get("label") == "Change"), None)
    return records.delegation(rec, {"library": token, "kinds": kinds, "change": change}, every)


def _lesson_problems(data, token, registry, lessons, every, add):
    """E1 (e): a `read` row for each lesson addressed to this module, whatever happened to it; and ONE row `none-for-this-module` for a LEARN
    document handed in that holds nothing for it; no other row names a handed-in document."""
    held = {(r.get("input"), r.get("id")): r for r in data.get("read", []) if r.get("kind") == "lesson"}
    addressed = {(i.sha256, it.get("id")) for i, it, _ in lessons}
    for inp, it, lib in lessons:
        row = held.get((inp.sha256, it.get("id")))
        if row is None:
            add(f"the lesson {_short(it.get('id'))} of {_short(inp.name)} is addressed to this module and is not under read")
        elif asks_of(it) == "attention":                      # 5.2 H1: read, once, as noted; nothing is put up for a decision
            if row.get("effect") != "noted" or row.get("from") != lib or row.get("text") != it.get("text"):
                add(f"the lesson {_short(it.get('id'))} of {_short(inp.name)} asks for attention: it is read once with the effect noted, and says who sent it and its text")
        elif row.get("effect") == "noted":
            add(f"the lesson {_short(it.get('id'))} of {_short(inp.name)} asks for a change: it is not only noted")
    if any("asks" not in it for _, it, _ in lessons) and not any(a.get("stands_for") == NO_ASKS for a in data.get("assumptions", [])):
        add("an item for this module says nothing of what it asks, and no assumption says it was read as attention (5.2 H1)")
    docs = {i.sha256: i for i in every if i.kind == "document" and isinstance(i.value, dict)}
    nothing = {i.sha256 for i, _, _ in lessons}
    for sha, inp in sorted(docs.items()):
        lib = _token_of(registry, inp.value.get("library"))
        rows = [r for (key, _), r in held.items() if key == sha and r.get("effect") == "none-for-this-module"]
        if lib == LESSON_MODULE and lib != token and sha not in nothing:
            if len(rows) != 1:
                add(f"{_short(inp.name)} holds nothing for this module and has no single read row with the effect none-for-this-module")
        elif rows:
            add(f"{_short(inp.name)} has a read row none-for-this-module and is not a document of {LESSON_MODULE} that holds nothing for this module")
    for (key, ident), row in held.items():
        if key in docs and row.get("effect") != "none-for-this-module" and (key, ident) not in addressed:
            add(f"the read row {_short(ident)} names an item of {_short(docs[key].name)} that is not addressed to this module")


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
