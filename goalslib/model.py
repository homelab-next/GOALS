"""The constants of the design: tokens, words, caps, the five record kinds and what each stores."""

TOKEN = "goals"
CONTRACT = 1

# the family tokens; one not in the list is kept as written, never refused
LIBRARIES = ("hunt", "clear", "harden", "assess", "strat2task", "path", "case", "learn", "asq", "loadout", "goals",
             "plans", "publish", "detect", "dissect")
LEVELS = ("strategic", "operational", "tactical")
OTHER = "other"
GATES = ("approve", "two-person")
DECISION_WORDS = ("approve", "reject")
# design 5.1: the computed states of a record; a flag is shown beside the state and never replaces it
STATES = ("draft", "approved-stated", "rejected-stated", "superseded")
FLAGS = ("review-due", "lapsed", "not-yet-valid")
# the standing of a decision, computed from the record it names
STANDINGS = ("counts", "outweighed", "stale", "superseded", "orphan", "unrecognised")
# design 5.2: no other word beside these, in any output
TRUST_WORDS = ("skeleton", "drafted", "reviewed", "tested")
LABELS = ("stated", "draft")

TEXT_CAP = 1000      # design 9.2: a text field and a list entry
LIST_CAP = 100       # entries shown of a list
ROWS_CAP = 200       # rows of one answer
NOTE_CAP = 20        # notes shown of one answer; the rest are counted
FILE_BYTES = 1 << 20     # the largest record or input file read
BODY_BYTES = 100_000     # design 2.5: the body file
SNAPSHOT_BYTES = 16 << 20
SNAPSHOT_IDS_CAP = 20_000
FILES_CAP = 10_000       # the most files read from one folder
INTAKE_FILES_CAP = 100   # design 2.6
GAP_NOTES_CAP = 20
MEASURES_CAP = 50
OBJECTIVES_CAP = 50
DECISIONS_CAP = 50
BODY_LINES_SHOWN = 1000
CONFLICTS_SHOWN = 20     # conflicts named for one authority; the rest are counted in a note

NOTES = {
    "stated": "stated: this decision is a claim written in a file, not an authenticated record",
    "stale": "stale: the decision was written against a different version of the record",
    "no_as_of": "review-due, lapsed and not-yet-valid were not checked: no as-of date was given",
    "no_validity": "validity was not checked: no as-of date was given",
}

# kind -> (folder, schema, ID prefix)
KINDS = {
    "document": ("documents", "goals-document/1", "DOC"),
    "objective": ("objectives", "goals-objective/1", "OBJ"),
    "line": ("lines", "goals-line/1", "LOE"),
    "authority": ("authorities", "goals-authority/1", "AUT"),
    "decision": ("decisions", "goals-decision/1", "DEC"),
}
KIND_ORDER = ("document", "objective", "line", "authority", "decision")
RECORD_KINDS = ("document", "objective", "line", "authority")
KIND_OF_PREFIX = {prefix: kind for kind, (_, _, prefix) in KINDS.items()}

# the keys a person may give in an input file (everything else is an unknown key, named and ignored)
INPUT_KEYS = {
    "document": ("schema", "level", "title", "issuer", "issued", "review_date", "body_file", "replaces"),
    "objective": ("schema", "statement", "level", "parent_document", "parent_objective", "measures", "replaces"),
    "line": ("schema", "name", "objectives", "end_state", "replaces"),
    "authority": ("schema", "role", "decisions", "issued_by", "valid_from", "valid_until", "delegable", "replaces"),
}
# the fields a content_hash is over (design 1.1 to 1.4; R1): what a person gave, as read. Not the ID, the date it was
# written, the notes, or the check against a snapshot.
CONTENT_FIELDS = {
    "document": ("level", "title", "issuer", "issued", "review_date", "body_sha256", "replaces"),
    "objective": ("statement", "level", "parent_document", "parent_objective", "measures", "replaces"),
    "line": ("name", "objectives", "end_state", "replaces"),
    "authority": ("role", "decisions", "issued_by", "valid_from", "valid_until", "delegable", "replaces"),
}

# the fixed wordings of the gaps (design 2.4, 6): the screen never withholds these (they are ours, not input)
GAP = {
    "no_parent_document": "objective has no parent document",
    "no_measure": "objective has no measure",
    "no_objective": "document has no objective",
    "no_issuer_document": "authority names no issuing document",
    "no_title": "title not stated",
    "no_issuer": "issuer not stated",
    "no_statement": "statement not stated",
    "no_name": "name not stated",
    "no_line_objectives": "line groups no objectives",
    "no_end_state": "line states no end state",
    "no_role": "authority names no role",
    "no_scope": "authority names no decision scope",
    "level": "level not in the known list, kept as other",
    "line_missing": "line names missing objective {x}",
    "level_empty": "level {x} has no records",
    "conflict": "conflict: {a} and {b} cover (library, gate, scope) with different roles",
    "lapsed": "authority {a} is lapsed (valid_until {d} before as-of {e})",
    "not_yet": "authority {a} is not yet valid (valid_from {d} after as-of {e})",
    "review_due": "record {a} is review-due (review_date {d} before as-of {e})",
    "dangling": "{what} names missing {kind} {x}",
    "body_missing": "body file is not there",
    "body_changed": "stale: the body file differs from its body_sha256",
    "body_cut": "body file exceeds 100000 bytes, truncated",
    "library": "library token not in the known list, kept as written",
    "window": "valid_until is before valid_from",
}
GAP_FIELD = {
    "missing": "required field missing: {f}",
    "not_text": "wrong type: {f} is not a text, read as missing",
    "not_list": "wrong type: {f} is not a list, read as empty",
    "not_date": "wrong type: {f} is not a date written YYYY-MM-DD, read as none",
    "not_bool": "wrong type: {f} is not true or false, read as false",
    "not_id": "wrong type: {f} is not an id of this kind, read as none",
    "invisible": "{f}: invisible or control characters were removed",
    "cut_text": "cut: {f} is longer than 1000 characters",
}
DEFAULT_ROWS = {
    "delegable": "delegable: false (default)",
    "level": "level: other (default)",
    "refs_unchecked": "references: not checked (no catalogue for {t})",
    "refs_many": "references: not checked (references to {n} libraries: a record holds the check of one)",
}
REF_GAPS = {
    "none": "names no item of the {t} catalogue",
    "many": "names {n} items of the {t} catalogue: a person must choose",
}
