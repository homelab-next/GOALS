"""The four records a person or an agent writes back (17.4, 17.9): outcome, issue, proposal and decision.

For each: a blank form to print (TOML, for a person to fill), a reader that takes a filled one as hostile input, and
`problems`, which holds the FORM only: allowed words, required one-line reasons, an item named by library, id and item hash, a
`person:` principal where the contract wants one. A model's decision, or a model's taking of a proposal, is not refused: it
counts for nothing, and `counts` says so. Both are written once; a correction is a new record naming the old one.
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
SCHEMAS = {"outcome": OUTCOME, "issue": ISSUE, "proposal": PROPOSAL, "decision": DECISION}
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
    DECISION: {"schema", "id", "about", "decision", "reason", "by", "made_at"},
}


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


def form(schema, library="", id="", sha256="", document="", phase="", file="", text="", line="", file_sha256="", acts=True):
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
        return (f"# {DECISION}: a person's decision about one item, until part 19 defines the hub's own. It names the item, not "
                f"the document it was read in.\n"
                f"schema = {_s(DECISION)}\n"
                f"id = \"\"   # a plain token you choose, used once among the proposals and decisions handed in\n"
                f"decision = \"\"   # {', '.join(DECISIONS)}\n"
                f"reason = \"\"   # one line; required for reject\n"
                f"by = \"person:\"   # a model's decision counts for nothing\n"
                f"made_at = \"\"   # UTC, YYYY-MM-DDTHH:MM:SSZ\n\n"
                f"[about]\nlibrary = {_s(library)}\nitem = {_s(id)}\nitem_sha256 = {_s(sha256)}\n"
                f"# proposal = \"\"   # the ID of the proposed row this accepts or rejects\n")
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
    found = [f"the key {_short(k)} is not one the record has" for k in sorted(record, key=str) if k not in KEYS[schema]]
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
    return found


def counts(record):
    """(whether the record counts, why not). Only a `person:` counts for a decision, and for the taking of a proposal; a
    principal that is a model or a persona is shown and counts for nothing. Never a refusal."""
    if not isinstance(record, dict):
        return False, "not a record"
    schema = record.get("schema")
    if schema == DECISION:
        by = record.get("by")
        if not (isinstance(by, str) and PERSON.fullmatch(by)):
            return False, "a decision counts only when a person made it"
    elif schema == PROPOSAL:
        taken = record.get("taken_by")
        if not (isinstance(taken, str) and PERSON.fullmatch(taken)):
            return False, "a proposal is taken only by a person"
    return True, ""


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
