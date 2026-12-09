"""What GOALS emits, as library-describe/1: its schemas, commands, tools and words. It reads no data folder (G24), so it is
public and the same wherever it is asked.

Only the commands that are built are listed: the contract test runs every example. `tools` lists the five tools of the
read-only MCP server (design 11.2).
"""

from . import __version__, contract
from .spine import REGISTRY, phasedoc
from .answer import SECTIONS
from .model import (CONTRACT, DECISION_WORDS, FLAGS, GATES, KIND_ORDER, LEVELS, LIBRARIES, LIST_CAP, ROWS_CAP, STANDINGS, STATES,
                    TEXT_CAP, TOKEN)

STATUS = (
    ("skeleton", "none", "a record that holds none of its content: nothing beyond an ID and a date"),
    ("drafted", "draft", "a person or a model wrote content; nobody else has confirmed it"),
    ("reviewed", "checked", "a person other than the author confirmed it, in an authenticated record from the host"),
    ("tested", "proven", "run against the real thing and recorded in an authenticated record from the host"),
)

SCHEMAS = {
    contract.CATALOGUE: {"private": True, "hash": {"field": "content_sha256", "without": ["content_sha256", "taken"]}},
    contract.DESCRIBE: {"private": False, "hash": None},
    # "private" here is of the schema; each answer says its own
    contract.ANSWER: {"private": False, "hash": None, "maps": ["trust.status", "data.items[].status"]},
    "goals-document/1": {"private": True, "form": "json", "hash": None},
    "goals-objective/1": {"private": True, "form": "json", "hash": None},
    "goals-line/1": {"private": True, "form": "json", "hash": None},
    "goals-authority/1": {"private": True, "form": "json", "hash": None},
    "goals-decision/1": {"private": True, "form": "json", "hash": None},
    "goals-authorities/1": {"private": True, "form": "json", "hash": None, "carried_in": "data of library-answer/1"},
}

COMMANDS = (
    {"name": "describe", "emits": contract.DESCRIBE, "arguments": [], "action_effect": "read-only",
     "example": ["describe", "--json"]},
    {"name": "catalogue", "emits": contract.CATALOGUE, "arguments": [], "action_effect": "read-only",
     "example": ["catalogue", "--json"]},
    {"name": "get", "emits": contract.ANSWER, "arguments": ["id", "section", "as-of", "catalogue"],
     "action_effect": "read-only", "example": ["get", "DOC-0001", "--as-of", "2026-06-01", "--json"],
     "unknown": ["get", "DOC-9999", "--json"]},
    {"name": "list", "emits": contract.ANSWER, "arguments": ["kind", "state", "level", "query", "limit", "as-of", "catalogue"],
     "action_effect": "read-only", "example": ["list", "--state", "approved-stated", "--json"]},
    {"name": "gaps", "emits": contract.ANSWER, "arguments": ["limit", "as-of", "catalogue"], "action_effect": "read-only",
     "example": ["gaps", "--as-of", "2026-06-01", "--json"]},
    {"name": "template", "emits": contract.ANSWER, "arguments": ["kind"], "action_effect": "read-only",
     "example": ["template", "objective", "--json"]},
    {"name": "authorities", "emits": contract.ANSWER, "arguments": ["for", "as-of", "catalogue", "document"],
     "action_effect": "read-only", "example": ["authorities", "--for", "clear", "--as-of", "2026-06-01", "--json"]},
    {"name": "check", "emits": contract.ANSWER, "arguments": ["as-of", "catalogue"], "action_effect": "read-only",
     "example": ["check", "--as-of", "2026-06-01", "--json"]},
    {"name": "scenarios", "emits": contract.ANSWER, "arguments": [], "action_effect": "read-only",
     "example": ["scenarios", "--json"]},
    # without --data these write nothing: they say what they would do (the example reads the shipped examples)
    {"name": "add", "emits": contract.ANSWER, "arguments": ["kind", "files", "date", "catalogue"],
     "action_effect": "changes", "example": ["add", "document", "--date", "2026-01-02", "--json"]},
    # a decision is a claim written in a file: `approved-stated` / `rejected-stated`; no MCP tool writes one
    {"name": "approve", "emits": contract.ANSWER, "arguments": ["id", "by", "date"], "action_effect": "changes",
     "example": ["approve", "OBJ-0001", "--by", "Reviewer Two", "--date", "2026-03-12", "--json"]},
    {"name": "reject", "emits": contract.ANSWER, "arguments": ["id", "by", "date", "reason"], "action_effect": "changes",
     "example": ["reject", "DOC-0003", "--by", "Reviewer Two", "--date", "2026-03-12", "--reason",
                 "The wording is unclear.", "--json"]},
)

# the MCP server's tools, each with the command it answers as (a find is a list with a query)
TOOLS = (("describe", "describe"), ("find", "list"), ("gaps", "gaps"), ("get", "get"), ("list", "list"), ("phase", "phase"))

PHASE = {
    # contract 17.7: what `phase` says about itself
    "inputs": ["phase-document", "record", "folder", "catalogue", "text"],
    "item_kinds": ["goal", "line", "authority"],
    # revision 5, E2: whether an operator can do an item of the kind and write an outcome against it; the registry says the same
    "kinds": [{"kind": "goal", "acts": False}, {"kind": "line", "acts": False}, {"kind": "authority", "acts": False}],
    "id_shape": {"goal": "GOAL-LOE-[0-9]{4,}-[OE]-[0-9]{2,}", "line": "LOE-[0-9]{4,}", "authority": "AUT-[0-9]{4,}"},
    "same_thing": {
        "goal": "the same while it rests on the same objective or effect of the chain and sits on the same line: its ID is GOAL-, "
                "the ID of the line and the ID of the effect (an objective a line names stands for its effects); its period, "
                "measure, concerns and wording move without making a new goal; a goal whose line no longer names its effect is "
                "retired; one whose effect the chain retired is proposed for retirement (a person decides)",
        "line": "the same ID: the line record's own, or the ID a taken proposal gave it, or the line of the owner's text it rests on",
        "authority": "the same ID: the authority record's own",
    },
    "catalogues": ["any library's library-catalogue/1 snapshot, to check what a goal concerns (<library>:<id>)"],
    "siblings": [],
    "reference_content": ["goals-authority/1 (who may decide what, by role; an authority item is reference content)"],
    "case_work": ["goals-line/1 (with the optional keys takes_in and period)", "phase-proposal/1", "phase-decision/1", "phase-outcome/1",
                  "phase-issue/1", "phase-document/1", "eval-ledger/1"],
    "complete_input": "the Strat2Task phase document, goals-line/1 records that name in takes_in the objectives or effects of its chain "
                      "each line takes in and give a period (or --period), and goals-authority/1 records with an entry for the library goals",
    "command": "phase [INPUT ...] [--case ID] [--made-at TIME] [--out DIR] [--context DIR] [--catalogue FILE]... [--period TEXT] [--json]",
    "forms": ["outcome new DOCUMENT ITEM", "issue new [DOCUMENT [ITEM]]"],
    "reads": {"upstream": "s2t", "also": ["learn", "eval"]},
    # revision 6: every decision read is asked of records.counts; a person's counts, a delegate's counts under an entry of a list at the level in force
    "decisions": "delegable",
}


def build():
    return {
        "schema": contract.DESCRIBE, "contract": CONTRACT,
        "part17_revision": phasedoc.REVISION,
        "part17_patch": phasedoc.PATCH,
        "library": TOKEN, "version": __version__,
        "title": "Guidance, objectives, authorities, lines of effort and strategy: records, gaps and exports",
        "schemas": {name: dict(rule) for name, rule in SCHEMAS.items()},
        "commands": [dict(command) for command in COMMANDS],
        "tools": [{"name": f"{TOKEN}_{name}", "command": command} for name, command in TOOLS],
        "vocab": {
            "status": [{"word": word, "tier": tier, "means": means} for word, tier, means in STATUS],
            "status_scope": None,
            "states": list(STATES),
            "flags": list(FLAGS),
            "standings": list(STANDINGS),
            "levels": list(LEVELS),
            "sections": {kind: list(names) for kind, names in SECTIONS.items()},
            "kinds": list(KIND_ORDER),
            "decision_words": list(DECISION_WORDS),
            # `changes` writes a record under --data; nothing changes a system
            "action_effect": ["read-only", "changes"],
            "gates": list(GATES),
            "libraries": list(LIBRARIES),
        },
        "phase": {key: (list(value) if isinstance(value, (list, tuple)) else dict(value) if isinstance(value, dict) else value)
                  for key, value in PHASE.items()},
        "common_arguments": ["json", "data", "context"],
        "private_inputs": ["--data", "--context", "FAMILY_PRIVATE_DIR"],
        # the private overlay: only its goals/ folder is read, only to add caution; an answer that read it is private
        "overlay": {"folder": "goals", "files": ["goals/catalogues/<token>.json", "goals/roles.toml"],
                    "adds": "caution only: a snapshot to compare with, a list of who holds which role that may be named in --by",
                    "private": True},
        "exit": {"0": "done", "1": "refused or a failed check", "2": "input it does not know or cannot read",
                 "3": "served, incomplete"},
        "limits": {"text": TEXT_CAP, "list": LIST_CAP, "rows": ROWS_CAP, "mcp_text": 60_000, "files_per_add": 100,
                   "gap_notes": 20, "body_bytes": 100_000, "snapshot_items": 20_000, "record_bytes": 1 << 20,
                   "measures": 50, "objectives_per_line": 50, "decision_entries": 50},
    }
