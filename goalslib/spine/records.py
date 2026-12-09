"""The four records a person or an agent writes back (17.4, 17.9): outcome, issue, proposal and decision.

For each: a blank form to print (TOML, for a person to fill), a reader that takes a filled one as hostile input, and
`problems`, which holds the FORM only: allowed words, required one-line reasons, an item named by library, id and item hash, a
`person:` principal where the contract wants one. A model's decision, or a model's taking of a proposal, is not refused: it
counts for nothing unless a list of authorized actions allows it (revision 6), and `counts` says so. Both are written once; a correction
is a new record naming the old one. Revision 6 adds the two records a decision may count under, `hub-actions/1` and `hub-level/1`, the
notice `phase-notice/1`, and `counts(decision, about_item, inputs)`: the ONE rule of whether a decision counts (docs/revision-6.md, section 4).
"""

import json
import os
import re
import tomllib
from pathlib import Path

from . import phasedoc, registry as registry_module
from .canon import plain, sha256
from .text import HEX, TEXT_CAP, TOKEN, is_one_line, is_time

OUTCOME, ISSUE, PROPOSAL, DECISION = "phase-outcome/1", "phase-issue/1", "phase-proposal/1", "phase-decision/1"
ACTIONS, LEVEL, NOTICE = "hub-actions/1", "hub-level/1", "phase-notice/1"          # revision 6
SCHEMAS = {"outcome": OUTCOME, "issue": ISSUE, "proposal": PROPOSAL, "decision": DECISION}
ORIGINS = ("directed", "recommended-approved", "recommended-modified", "recommended-rejected", "delegated")      # 6, section 3
DECIDES = ("accept", "reject", "either")                                                                        # an action's `decision`
TELLS = ("after", "now")
UNDER_KEYS = ("actions", "actions_sha256", "entry", "level")
ACTION_KEYS = ("id", "what", "decision", "library", "about_kind", "change", "role", "from_level", "tell", "checked_by")
RESTRAINT_KEYS = ("id", "what", "library", "about_kind", "change", "never", "only_within", "checked_by")
LEVELS_CAP = 20
ENTRIES_CAP = 200
RESULTS = ("done", "done-differently", "partly", "not-done", "not-applicable")
NEEDS_WHAT = ("done-differently", "partly")
ISSUE_KINDS = ("blocked", "missing", "wrong", "unclear", "slow", "other")
DECISIONS = ("accept", "reject")
PRINCIPAL = re.compile(r"(person|model|persona):[A-Za-z0-9][A-Za-z0-9 ._@-]{0,98}")
PERSON = re.compile(r"person:[A-Za-z0-9][A-Za-z0-9 ._@-]{0,98}")
LOCATOR = re.compile(r"[A-Za-z][A-Za-z0-9+.-]{0,30}:[^\s]{1,200}")
MAX_BYTES = 200_000
KEYS = {
    OUTCOME: {"schema", "id", "item", "document", "result", "what", "values", "evidence", "by", "made_at"},
    ISSUE: {"schema", "id", "item", "phase", "kind", "what", "by", "made_at"},
    PROPOSAL: {"schema", "id", "source", "becomes", "by", "taken_by"},
    DECISION: {"schema", "id", "about", "decision", "reason", "by", "made_at", "origin", "as_role", "under"},
    ACTIONS: {"schema", "id", "issued_by", "made_at", "levels", "action", "restraint"},
    LEVEL: {"schema", "id", "level", "set_by", "made_at", "reason"},
    NOTICE: {"schema", "id", "about", "decision", "by", "as_role", "under", "made_at", "text"},
}
KEPT_AND_NOTED = (ACTIONS, LEVEL)                  # a list and a level record keep a key they do not know, and say so (revision 6, section 2)


# ---------------------------------------------------------------- reading

def read(source):
    """(record, notes) of a path or of the text of a record. Hostile input: a size cap, a depth cap, no key twice, no float. The
    record is None when nothing usable was found, with a note saying why; never a traceback. A float is read as its text."""
    try:
        if isinstance(source, os.PathLike) or (isinstance(source, str) and "\n" not in source and len(source) < 4096
                                               and os.path.isfile(source)):
            path = Path(source)
            if path.stat().st_size > MAX_BYTES:
                return None, ["the record is too large to read"]
            raw = path.read_bytes()
        else:
            raw = source if isinstance(source, bytes) else str(source).encode("utf-8", "surrogatepass")
        if len(raw) > MAX_BYTES:
            return None, ["the record is too large to read"]
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None, ["the record is not UTF-8 text"]
    except OSError:
        return None, ["the record cannot be read"]
    if "\x00" in text:
        return None, ["the record is not text"]
    try:
        if phasedoc.depth_of(text) > phasedoc.MAX_DEPTH:
            return None, ["the record is nested too deeply"]
        value = phasedoc.loads(text) if text.lstrip().startswith("{") else tomllib.loads(text)
    except (ValueError, RecursionError):
        return None, ["the record cannot be read as TOML or JSON"]
    if not isinstance(value, dict):
        return None, ["the record is not a table"]
    return plain(value), []


def sha256_of(record):
    """The hash of a record: of its canonical JSON (contract part 9)."""
    return sha256(record)


# ---------------------------------------------------------------- the form

def _s(value):
    return json.dumps("" if value is None else str(value), ensure_ascii=True)


NOT_ACTED_ON = "this kind of item is not something an outcome is written against"


def ready_id(prefix, library, item_id, item_sha256):
    """The `id` an outcome (`out-`) or an issue (`iss-`) form is made with (17.9, E9): the prefix and the first 8 hex digits of the SHA-256 of the
    canonical JSON of [library, the item's ID, the item's own hash]."""
    return prefix + sha256_of([library, item_id, item_sha256])[:8]


def form(schema, library="", id="", sha256="", document="", phase="", file="", text="", line="", file_sha256="", acts=True, under=None, role=""):
    """The blank form of a record, in TOML, with what is known filled in. A person fills the rest; `problems` then holds it. An outcome or an
    issue form made for an item has its `id` filled (17.9, E9); an outcome form for an item whose kind has `acts: false` starts with a comment
    that says no outcome is written against it."""
    schema = SCHEMAS.get(schema, schema)
    named = bool(library and id and sha256)
    def ref_block(name):
        return f"[{name}]\nlibrary = {_s(library)}\nid = {_s(id)}\nsha256 = {_s(sha256)}\n"

    if schema == OUTCOME:
        return ((f"# {NOT_ACTED_ON}\n" if not acts else "") +
                f"# {OUTCOME}: what was done about one item. Written once; a correction is a new record naming the old one.\n"
                f"schema = {_s(OUTCOME)}\n"
                + (f"id = {_s(ready_id('out-', library, id, sha256))}   # filled in: a plain token, so that a module can cite this record by it\n" if named else
                   "# id = \"\"   # optional: a plain token, so that a module can cite this record by it (without one, by its hash)\n") +
                f"document = {_s(document)}   # the data hash of the document acted on: a hint\n"
                f"result = \"\"   # {', '.join(RESULTS)}\n"
                f"what = \"\"   # one line; required for {' and '.join(NEEDS_WHAT)}\n"
                f"evidence = []   # hashes and locators only\n"
                f"by = \"person:\"   # who acted\n"
                f"made_at = \"\"   # UTC, YYYY-MM-DDTHH:MM:SSZ\n\n"
                + ref_block("item") +
                "\n# a value is written on the outcome of the act that produced it, once:\n"
                "# [[values]]\n# measure = \"\"\n# value = \"\"\n# unit = \"\"\n# how = \"\"\n")
    if schema == ISSUE:
        return (f"# {ISSUE}: a note made on the spot when something got in the way. No analysis.\n"
                f"schema = {_s(ISSUE)}\n"
                + (f"id = {_s(ready_id('iss-', library, id, sha256))}   # filled in: a plain token, so that a module can cite this record by it\n" if named else
                   "# id = \"\"   # optional: a plain token, so that a module can cite this record by it (without one, by its hash)\n") +
                f"phase = {_s(phase)}   # the module's token, so it can be routed when no item is named\n"
                f"kind = \"\"   # {', '.join(ISSUE_KINDS)}\n"
                f"what = \"\"   # one line\n"
                f"by = \"person:\"\n"
                f"made_at = \"\"   # UTC, YYYY-MM-DDTHH:MM:SSZ\n"
                + ("\n" + ref_block("item") if id else "\n# [item]   # name the item if there is one\n# library = \"\"\n# id = \"\"\n# sha256 = \"\"\n"))
    if schema == PROPOSAL:
        return (f"# {PROPOSAL}: turns a line of the owner's text into an item. Until a person takes it, the item is only proposed.\n"
                f"schema = {_s(PROPOSAL)}\n"
                f"id = \"\"   # a plain token you choose, used once among the proposals and decisions handed in\n"
                f"by = \"person:\"   # who proposed it: person:, model: or persona:\n"
                f"taken_by = \"\"   # the person who took it, or empty. Only a person: counts.\n\n"
                f"[source]\nfile = {_s(file)}\ntext = {_s(text)}   # the line's own text\n"
                f"sha256 = {_s(file_sha256)}   # a hint\nline = {line if isinstance(line, int) else 0}   # a hint\n\n"
                f"[becomes]   # the item, in the library's schema\nlibrary = {_s(library)}\nkind = \"\"\nid = \"\"   # optional: the item's own ID\n"
                f"text = \"\"\n")
    if schema == DECISION:
        if not isinstance(under, dict):          # the plain form: revision 5's, and from 6.1 (P9) it offers the `origin` words in its comments
            return (f"# {DECISION}: a person's decision about one item, until part 19 defines the hub's own. It names the item, not "
                    f"the document it was read in.\n"
                    f"schema = {_s(DECISION)}\n"
                    f"id = \"\"   # a plain token you choose, used once among the proposals and decisions handed in\n"
                    f"decision = \"\"   # {', '.join(DECISIONS)}\n"
                    f"reason = \"\"   # one line; required for reject\n"
                    f"by = \"person:\"   # a model's decision counts for nothing\n"
                    f"made_at = \"\"   # UTC, YYYY-MM-DDTHH:MM:SSZ\n"
                    f"# origin = \"\"   # optional: {', '.join(ORIGINS)}; left out it reads as `not stated`\n"
                    f"# as_role = \"\"   # optional: the role you claim to hold, a plain token\n\n"
                    f"[about]\nlibrary = {_s(library)}\nitem = {_s(id)}\nitem_sha256 = {_s(sha256)}\n"
                    f"# proposal = \"\"   # the ID of the proposed row this accepts or rejects\n")
        return (f"# {DECISION}: a decision about one item, made under a list of authorized actions. It names the item, not "
                f"the document it was read in.\n"
                f"schema = {_s(DECISION)}\n"
                f"id = \"\"   # a plain token you choose, used once among the proposals and decisions handed in\n"
                f"decision = \"\"   # {', '.join(DECISIONS)}\n"
                f"reason = \"\"   # one line; required for reject\n"
                f"by = \"person:\"   # a model's decision counts for nothing, unless a list of authorized actions allows it (see [under])\n"
                f"made_at = \"\"   # UTC, YYYY-MM-DDTHH:MM:SSZ\n"
                f"origin = \"delegated\"   # {', '.join(ORIGINS)}\n"
                f"as_role = {_s(role)}   # the role you claim to hold: a stated claim, not checked here\n\n"
                f"[about]\nlibrary = {_s(library)}\nitem = {_s(id)}\nitem_sha256 = {_s(sha256)}\n"
                f"# proposal = \"\"   # the ID of the proposed row this accepts or rejects\n\n"
                f"[under]   # the list and the entry this is made under, and the level in force when this form was made\n"
                + "".join(f"{k} = {_s(under.get(k))}\n" for k in UNDER_KEYS))
    raise ValueError("not a record of the family")


# ---------------------------------------------------------------- the form checked

def _short(value):
    return phasedoc._short(value)


def _line(record, key, label=None, required=True):
    value = record.get(key)
    label = label or key
    if value is None or value == "":
        return [f"{label} is required"] if required else []
    if not isinstance(value, str):
        return [f"{label} is a text"]
    if not is_one_line(value):
        return [f"{label} is one line of at most {TEXT_CAP} characters"]
    return []


def _item_ref(ref, label, registry):
    if not isinstance(ref, dict):
        return [f"{label} is the item: its library, id and sha256"]
    found = [f"{label} has the key {_short(k)}, which is not one of library, id, sha256" for k in ref
             if k not in ("library", "id", "sha256")]
    module = registry.find(ref.get("library")) if isinstance(ref.get("library"), str) else None
    if module is None:
        found.append(f"{label}.library is not a module of the registry")
    elif module["token"] != ref["library"]:
        found.append(f"{label}.library is an alias: the token is {module['token']}")
    if not isinstance(ref.get("id"), str) or not ref.get("id") or not is_one_line(ref["id"], 200):
        found.append(f"{label}.id is the item's own ID")
    if not isinstance(ref.get("sha256"), str) or not HEX.fullmatch(ref["sha256"]):
        found.append(f"{label}.sha256 is the item's own hash: 64 hex digits")
    return found


def _about(ref, registry):
    if not isinstance(ref, dict):
        return ["about is the item decided: its library, item, item_sha256 and, where there is one, proposal"]
    found = [f"about has the key {_short(k)}, which is not one of library, item, item_sha256, proposal" for k in ref
             if k not in ("library", "item", "item_sha256", "proposal")]
    module = registry.find(ref.get("library")) if isinstance(ref.get("library"), str) else None
    if module is None:
        found.append("about.library is not a module of the registry")
    elif module["token"] != ref["library"]:
        found.append(f"about.library is an alias: the token is {module['token']}")
    if not (isinstance(ref.get("item"), str) and TOKEN.fullmatch(ref["item"])):
        found.append("about.item is the item's own ID, a plain token")
    if not isinstance(ref.get("item_sha256"), str) or not HEX.fullmatch(ref["item_sha256"]):
        found.append("about.item_sha256 is the item's own hash: 64 hex digits")
    if "proposal" in ref and not (isinstance(ref["proposal"], str) and TOKEN.fullmatch(ref["proposal"])):
        found.append("about.proposal is the ID of a proposed row, a plain token")
    return found


def _id(record):
    value = record.get("id")
    if not (isinstance(value, str) and TOKEN.fullmatch(value)):
        return ["id is a plain token the writer chooses"]
    return []


def _principal(record, key, need_person=False):
    value = record.get(key)
    if not isinstance(value, str) or not PRINCIPAL.fullmatch(value):
        return [f"{key} is a principal: person:<name>, model:<name> or persona:<name>"]
    return []


def _time(record, key):
    if not is_time(record.get(key)):
        return [f"{key} is a UTC time: YYYY-MM-DDTHH:MM:SSZ"]
    return []


def _word(record, key, words):
    if record.get(key) not in words:
        return [f"{key} is one of: {', '.join(words)}"]
    return []


def problems(record, registry=None):
    """What is wrong with the form of a record: [] when it is whole. Form only: what it says is nobody's business here. A model's
    decision is not a problem; `counts` says it counts for nothing."""
    registry = registry or registry_module.default()
    if not isinstance(record, dict):
        return ["the record is not a table"]
    schema = record.get("schema")
    if not isinstance(schema, str) or schema not in KEYS:
        return [f"schema is one of: {', '.join(sorted(KEYS))}"]
    found = [f"the key {_short(k)} is not one the record has" for k in sorted(record, key=str)
             if k not in KEYS[schema] and schema not in KEPT_AND_NOTED]
    if schema in (OUTCOME, ISSUE) and "id" in record:
        found += _id(record)                                 # C3: optional; where it is there it is a plain token
    if schema == OUTCOME:
        found += _item_ref(record.get("item"), "item", registry)
        found += _word(record, "result", RESULTS)
        found += _line(record, "what", required=record.get("result") in NEEDS_WHAT)
        if record.get("document") not in (None, "") and not (isinstance(record["document"], str) and HEX.fullmatch(record["document"])):
            found.append("document is the data hash of the document acted on: 64 hex digits, or left out")
        found += _principal(record, "by") + _time(record, "made_at")
        evidence = record.get("evidence", [])
        if not isinstance(evidence, list):
            found.append("evidence is a list")
        else:
            for entry in evidence:
                if not (isinstance(entry, str) and (HEX.fullmatch(entry) or LOCATOR.fullmatch(entry))) or phasedoc._PATH.search(str(entry)) or re.search(r":[/~\\]", str(entry)):
                    found.append("evidence holds hashes and locators only (a hash, or name:place with no space and no path)")
                    break
        values = record.get("values", [])
        if not isinstance(values, list):
            found.append("values is a list of {measure, value, unit, how}")
        else:
            for number, row in enumerate(values, 1):
                if not isinstance(row, dict):
                    found.append(f"values row {number} is {{measure, value, unit, how}}")
                    continue
                found += [f"values row {number}: the key {_short(k)} is not one of measure, value, unit, how"
                          for k in row if k not in ("measure", "value", "unit", "how")]
                found += [f"values row {number}: {m}" for key in ("measure", "how") for m in _line(row, key)]
                found += [f"values row {number}: {m}" for m in _line(row, "unit", required=False)]
                value = row.get("value")
                if isinstance(value, bool) or not (isinstance(value, int) or (isinstance(value, str) and value and is_one_line(value))):
                    found.append(f"values row {number}: value is a whole number or a text (write a decimal as text)")
    elif schema == ISSUE:
        if "item" in record and record["item"] not in (None, {}):
            found += _item_ref(record["item"], "item", registry)
        module = registry.find(record.get("phase")) if isinstance(record.get("phase"), str) else None
        if module is None:
            found.append("phase is the token of a module of the registry")
        elif module["token"] != record["phase"]:
            found.append(f"phase is an alias: the token is {module['token']}")
        found += _word(record, "kind", ISSUE_KINDS) + _line(record, "what") + _principal(record, "by") + _time(record, "made_at")
    elif schema == PROPOSAL:
        found += _id(record)
        source, becomes = record.get("source"), record.get("becomes")
        if not isinstance(source, dict):
            found.append("source is the file's name and the line's own text")
        else:
            file = source.get("file")
            if not isinstance(file, str) or not file or "/" in file or "\\" in file or not is_one_line(file, 200):
                found.append("source.file is a file's name, with no folder path")
            found += [f"source.{m}" for m in _line(source, "text")]
            if source.get("sha256") not in (None, "") and not (isinstance(source["sha256"], str) and HEX.fullmatch(source["sha256"])):
                found.append("source.sha256 is a hint: 64 hex digits, or left out")
            if "line" in source and (isinstance(source["line"], bool) or not isinstance(source["line"], int) or source["line"] < 0):
                found.append("source.line is a hint: a whole number, or left out")
        if not isinstance(becomes, dict):
            found.append("becomes is the item, in the library's schema")
        else:
            module = registry.find(becomes.get("library")) if isinstance(becomes.get("library"), str) else None
            if module is None:
                found.append("becomes.library is a module of the registry")
            else:
                if becomes.get("id") not in (None, "") and not (isinstance(becomes["id"], str) and TOKEN.fullmatch(becomes["id"])):
                    found.append("becomes.id is a plain token")
                if module["kinds"] and not (isinstance(becomes.get("kind"), str) and becomes["kind"] in module["kinds"]):
                    found.append(f"becomes.kind is an item kind of {module['token']}: {', '.join(module['kinds'])}")
                shape = registry.id_shape(module["token"], becomes.get("kind")) if becomes.get("id") and isinstance(becomes.get("kind"), str) else None
                if shape is not None and not (isinstance(becomes.get("id"), str) and shape.fullmatch(becomes["id"])):
                    found.append(f"becomes.id is not of the shape of a {becomes.get('kind')} ID")
            found += [f"becomes.{m}" for m in _line(becomes, "text")]
            if not module and not is_one_line(becomes.get("kind", "") if isinstance(becomes.get("kind"), str) else ""):
                found.append("becomes.kind is one line")
        found += _principal(record, "by")
        taken = record.get("taken_by")
        if taken not in (None, "") and not (isinstance(taken, str) and PRINCIPAL.fullmatch(taken)):
            found.append("taken_by is a principal, or left empty")
    elif schema == DECISION:
        found += _id(record) + _about(record.get("about"), registry)
        found += _word(record, "decision", DECISIONS)
        found += _line(record, "reason", required=record.get("decision") == "reject")
        found += _principal(record, "by") + _time(record, "made_at")
        if "origin" in record and record["origin"] not in ORIGINS:
            found.append(f"origin is one of: {', '.join(ORIGINS)}, or left out")
        if "as_role" in record and not (isinstance(record["as_role"], str) and TOKEN.fullmatch(record["as_role"])):
            found.append("as_role is the role the maker claims: a plain token, or left out")
        if "under" in record:
            found += _under(record["under"])
    elif schema == ACTIONS:
        found += _actions_form(record, registry)
    elif schema == LEVEL:
        found += _id(record) + _principal(record, "set_by") + _time(record, "made_at") + _line(record, "level") + _line(record, "reason", required=False)
    elif schema == NOTICE:
        found += _id(record) + _about(record.get("about"), registry) + _word(record, "decision", DECISIONS) + _principal(record, "by")
        found += _time(record, "made_at") + _line(record, "text")
        if "as_role" in record and not (isinstance(record["as_role"], str) and TOKEN.fullmatch(record["as_role"])):
            found.append("as_role is a plain token, or left out")
        found += _under(record.get("under"))
    return found


def _under(under):
    """What is wrong with the form of `under` of a decision or a notice (revision 6, section 3): [] when it is whole."""
    if not isinstance(under, dict):
        return ["under is {actions, actions_sha256, entry, level}: the list, its hash, the entry and the level the decision was made under"]
    found = [f"under has the key {_short(k)}, which is not one of {', '.join(UNDER_KEYS)}" for k in under if k not in UNDER_KEYS]
    for key in ("actions", "entry"):
        if not (isinstance(under.get(key), str) and TOKEN.fullmatch(under[key])):
            found.append(f"under.{key} is a plain token")
    if not (isinstance(under.get("actions_sha256"), str) and HEX.fullmatch(under["actions_sha256"])):
        found.append("under.actions_sha256 is the list's own hash: 64 hex digits")
    if not (isinstance(under.get("level"), str) and is_one_line(under["level"], 60) and under["level"]):
        found.append("under.level is one line: a level word of the list")
    return found


def _actions_form(record, registry):
    """The form problems of a `hub-actions/1`. What is usable in an entry is not decided here: an entry that is not usable never allows anything,
    and `counts` says why (a word it does not know is read the cautious way, never refused)."""
    found = _id(record) + _principal(record, "issued_by") + _time(record, "made_at")
    levels = record.get("levels")
    if not (isinstance(levels, list) and 1 <= len(levels) <= LEVELS_CAP and all(isinstance(w, str) and w and is_one_line(w, 60) for w in levels)
            and len(set(levels)) == len(levels)):
        found.append(f"levels is a list of one to {LEVELS_CAP} different level words, lowest first, each one line")
    seen = set()
    for key, required in (("action", ("what", "checked_by")), ("restraint", ("what", "checked_by"))):
        rows = record.get(key, [])
        if not (isinstance(rows, list) and len(rows) <= ENTRIES_CAP):
            found.append(f"{key} is a list of at most {ENTRIES_CAP} tables")
            continue
        for number, row in enumerate(rows, 1):
            where = f"{key} {number}"
            if not isinstance(row, dict):
                found.append(f"{where} is a table")
                continue
            if not (isinstance(row.get("id"), str) and TOKEN.fullmatch(row["id"])):
                found.append(f"{where}: id is a plain token")
            elif row["id"] in seen:
                found.append(f"{where}: the id {_short(row['id'])} is held by two entries")
            else:
                seen.add(row["id"])
            for need in required:
                if not (isinstance(row.get(need), str) and row[need] and is_one_line(row[need])):
                    found.append(f"{where}: {need} is required: one line" + (" (`nothing` is a legal value)" if need == "checked_by" else ""))
    return found


def notes(record):
    """[note] for a record that keeps what it does not know (revision 6): the keys of a list, a level record or an entry that no one reads."""
    if not isinstance(record, dict):
        return []
    found = []
    schema = record.get("schema")
    if schema in KEPT_AND_NOTED:
        found += [f"the key {_short(k)} is not one the record has: it is kept and read by nobody" for k in sorted(record, key=str)
                  if k not in KEYS[schema]]
    if schema == ACTIONS:
        for key, known in (("action", ACTION_KEYS), ("restraint", RESTRAINT_KEYS)):
            rows = record.get(key)
            for row in rows if isinstance(rows, list) else []:
                if isinstance(row, dict):
                    found += [f"{key} {_short(row.get('id'))}: the key {_short(k)} is not one it has: it is kept and read by nobody"
                              for k in sorted(row, key=str) if k not in known]
    return found


# ---------------------------------------------------------------- does a decision count (revision 6, section 4)

def _authority(inputs):
    """([(list, hash)], [level record]) of the `hub-actions/1` and `hub-level/1` records among the inputs. `inputs` is an inputs.Loaded, a list of
    inputs.Input, or None."""
    if inputs is None:
        return [], []
    items = inputs._all() if hasattr(inputs, "_all") else inputs
    lists, levels = [], []
    for item in items:
        value = getattr(item, "value", None)
        if getattr(item, "kind", None) != "record" or not isinstance(value, dict):
            continue
        if value.get("schema") == ACTIONS:
            lists.append((value, item.sha256 or sha256_of(value)))
        elif value.get("schema") == LEVEL:
            levels.append(value)
    return lists, levels


def _said(text, cap=60):
    return phasedoc._short(text)[:cap] if isinstance(text, str) else "?"


def level_in_force(actions, level_records, made_at):
    """(the level word in force, [note]) for a decision made at `made_at` under a list: the newest `hub-level/1` whose `made_at` is not later than
    the decision's; none, or a word the list does not hold, is the lowest word of the list's `levels` (with a note for the second)."""
    levels = [w for w in (actions.get("levels") if isinstance(actions.get("levels"), list) else []) if isinstance(w, str) and w]
    if not levels:
        return None, ["the list holds no level word"]
    lowest = levels[0]
    if not is_time(made_at):
        return lowest, ["the decision has no usable time: the lowest level is read"]
    found = [r for r in level_records if is_time(r.get("made_at")) and r["made_at"] <= made_at]
    if not found:
        return lowest, []
    newest = max(found, key=lambda r: (r["made_at"], sha256_of(r)))
    word = newest.get("level")
    if isinstance(word, str) and word in levels:
        return word, []
    return lowest, [f"the level record {_said(newest.get('id'))} names a level word the list does not hold: the lowest is read"]


def _matches_item(entry, library, kind, change, registry, cautious):
    """(whether an entry's matching keys fit, what did not). `cautious`: a restraint, which applies when what it asks cannot be told."""
    want = entry.get("library", "*")
    if want != "*":
        said = registry.find(want) if isinstance(want, str) else None
        got = registry.find(library) if isinstance(library, str) else None
        if cautious and (said is None or got is None):
            pass
        elif said is None or said is not got:
            return False, "library"
    for key, have in (("about_kind", kind), ("change", change)):
        if key in entry:
            if cautious and (have is None or not isinstance(entry[key], str)):
                continue
            if not isinstance(entry[key], str) or entry[key] != have:
                return False, key
    return True, ""


def action_unusable(entry, levels, registry=None):
    """Why an entry of `action` is not usable, or None. An entry that is not usable never allows anything."""
    registry = registry or registry_module.default()
    if not isinstance(entry, dict):
        return "the entry is not a table"
    if not (isinstance(entry.get("id"), str) and TOKEN.fullmatch(entry["id"])):
        return "the entry has no usable id"
    if entry.get("decision") not in DECIDES:
        return f"its decision word {_said(entry.get('decision'))} is not one of: {', '.join(DECIDES)}"
    if entry.get("tell") not in TELLS:
        return f"its tell word {_said(entry.get('tell'))} is not one of: {', '.join(TELLS)}"
    if entry.get("from_level") not in levels:
        return f"its level word {_said(entry.get('from_level'))} is not one the list holds"
    if entry.get("library") != "*" and not (isinstance(entry.get("library"), str) and registry.find(entry["library"])):
        return f"its library {_said(entry.get('library'))} is not `*` or a module of the registry"
    role = entry.get("role")
    if not (isinstance(role, str) and (role == "*" or TOKEN.fullmatch(role))):
        return "its role is a plain token or `*`"
    for key in ("about_kind", "change"):
        if key in entry and not (isinstance(entry[key], str) and is_one_line(entry[key], 100) and entry[key]):
            return f"its {key} is one line, or left out"
    if not (isinstance(entry.get("checked_by"), str) and entry["checked_by"]):
        return "it does not say what checks it (`checked_by`; `nothing` is a legal value)"
    return None


def _kinds(about_item):
    """The kinds of the items the row a decision is about concerns (revision 6 patch 1, P1): `about_item["kinds"]`, a list, or the one `kind`. Empty:
    the item could not be told."""
    item = about_item if isinstance(about_item, dict) else {}
    if isinstance(item.get("kinds"), list):
        return [k for k in item["kinds"] if isinstance(k, str)]
    return [item["kind"]] if isinstance(item.get("kind"), str) else []


def _kind_and_change(decision, about_item):
    """(library, kind, change) of the item a decision's row concerns, from `about_item`: a table with `library` (the module whose row is decided:
    for a lesson, the module that received it), `kind` (the kind of the item the row concerns) and `change` (a lesson's `Change` word); an item
    of a phase document may be given as it is (its `shown` row `Change` is read). Anything not given is None, and a key an entry asks for is then
    NOT matched by an action (and is matched by a restraint)."""
    about = decision.get("about") if isinstance(decision.get("about"), dict) else {}
    item = about_item if isinstance(about_item, dict) else {}
    library = item.get("library") if isinstance(item.get("library"), str) else about.get("library")
    kind = item.get("kind") if isinstance(item.get("kind"), str) else None
    change = item.get("change") if isinstance(item.get("change"), str) else None
    if change is None and isinstance(item.get("shown"), list):
        change = next((r.get("text") for r in item["shown"] if isinstance(r, dict) and r.get("label") == "Change" and isinstance(r.get("text"), str)),
                      None)
    return library, kind, change


def delegation(decision, about_item=None, inputs=None, registry=None):
    """The whole answer of the rule of revision 6 (docs/revision-6.md, section 4) for a decision: {counts, reason, entry, level, notes}. `entry` is
    the action that allows it, or None; `level` the level in force, where a list was found; `notes` what was read the cautious way. The nine
    steps, in order; nothing here raises for hostile data."""
    registry = registry or registry_module.default()
    out = {"counts": False, "reason": "", "entry": None, "level": None, "notes": []}

    def no(reason):
        out.update(counts=False, reason=reason)
        return out
    if not isinstance(decision, dict):
        return no("not a record")
    by = decision.get("by")
    if isinstance(by, str) and PERSON.fullmatch(by):                                                  # 1
        out.update(counts=True, reason="a person decided")
        return out
    lists, level_records = _authority(inputs)
    if not lists:                                                                                      # 2
        return no("no list of authorized actions was handed in")
    under = decision.get("under")
    under = under if isinstance(under, dict) else {}
    named = [(value, sha) for value, sha in lists if isinstance(under.get("actions"), str) and value.get("id") == under["actions"]
             and under.get("actions_sha256") == sha]
    if not named:                                                                                      # 3
        return no("the decision names no list among the inputs: it has no `under`, or the list's id or hash is not one handed in")
    actions = named[0][0]
    issued = actions.get("issued_by")
    if not (isinstance(issued, str) and PERSON.fullmatch(issued)):                                     # 4
        return no("the list was not issued by a person: it counts for nothing")
    library, kind, change = _kind_and_change(decision, about_item)
    kinds = _kinds(about_item)
    levels = [w for w in actions.get("levels", []) if isinstance(w, str)] if isinstance(actions.get("levels"), list) else []
    for restraint in actions.get("restraint", []) if isinstance(actions.get("restraint"), list) else []:     # 5
        if not isinstance(restraint, dict):
            return no("a restraint applies that only a person can read (it is not a table)")
        fits = any(_matches_item(restraint, library, k, change, registry, True)[0] for k in (kinds or [None]))     # a restraint applies if ANY item fits
        if fits:
            rid = restraint.get("id") if isinstance(restraint.get("id"), str) and TOKEN.fullmatch(restraint["id"]) else "?"
            if restraint.get("never") is True:
                return no(f"the restraint {rid} applies: never")
            return no("a restraint applies that only a person can read" + f" ({rid})")
    entries = actions.get("action") if isinstance(actions.get("action"), list) else []                 # 6
    entry = next((e for e in entries if isinstance(e, dict) and e.get("id") == under.get("entry")), None)
    if entry is None:
        return no("the entry the decision names is not in the list")
    why = action_unusable(entry, levels, registry)
    if why:
        return no(f"the entry {_said(entry.get('id'))} is not usable: {why}")
    if entry["decision"] not in ("either", decision.get("decision")):
        return no(f"the entry {entry['id']} does not match: decision")
    if "about_kind" in entry and not kinds:                                                            # P1: where no item can be found, an entry that gives a kind does not fit
        return no(f"the entry {entry['id']} does not match: about_kind (the item the row concerns could not be told)")
    for one in kinds or [None]:                                                                        # P1: only if EVERY item the lesson names fits
        fits, key = _matches_item(entry, library, one, change, registry, False)
        if not fits:
            return no(f"the entry {entry['id']} does not match: {key}")
    if entry["role"] != "*" and entry["role"] != decision.get("as_role"):
        return no(f"the entry {entry['id']} does not match: role")
    level, notes_ = level_in_force(actions, level_records, decision.get("made_at"))
    out["level"], out["notes"] = level, notes_
    if levels.index(level) < levels.index(entry["from_level"]):                                       # 7
        return no(f"the level in force, {_said(level)}, is below {_said(entry['from_level'])}, the lowest level the entry {entry['id']} allows")
    if under.get("level") != level:                                                                    # 8
        return no("the decision names a level that was not in force")
    out.update(counts=True, reason=f"allowed by {entry['id']} at level {_said(level)}", entry=entry)  # 9
    return out


def counts(record, about_item=None, inputs=None):
    """(whether the record counts, why, the action entry that allows it or None). A decision: the nine steps of docs/revision-6.md, section 4
    (given no inputs it answers as steps 1 and 2: only a person's counts). The taking of a proposal counts only when a `person:` took it.
    A principal that is a model or a persona is shown and counts for nothing. Never a refusal."""
    if not isinstance(record, dict):
        return False, "not a record", None
    schema = record.get("schema")
    if schema == DECISION:
        got = delegation(record, about_item, inputs)
        return got["counts"], got["reason"], got["entry"]
    if schema == PROPOSAL:
        taken = record.get("taken_by")
        if not (isinstance(taken, str) and PERSON.fullmatch(taken)):
            return False, "a proposal is taken only by a person", None
    return True, "", None


def taken(record):
    """Whether a proposal was taken by a person (so that its item may be `current`)."""
    return record.get("schema") == PROPOSAL and counts(record)[0]


# ---------------------------------------------------------------- finding the item a record names

def locate(record, document):
    """(the item of a document, how it compares) for the item an outcome or a decision names. Found by the item's ID: an item
    reworded since still is found, and the answer says so. `same`; `reworded` (the ID is there, the item's hash is not the one
    written down); `missing`. The item the record names is `item` of an outcome and an issue, `about` of a decision."""
    decision = record.get("schema") == DECISION
    ref = record.get("about") if decision else record.get("item")
    if not isinstance(ref, dict):
        return None, "missing"
    ident, sha = (ref.get("item"), ref.get("item_sha256")) if decision else (ref.get("id"), ref.get("sha256"))
    for item in document.get("items", []):
        if item.get("id") == ident:
            return item, "same" if item.get("sha256") == sha else "reworded"
    return None, "missing"
