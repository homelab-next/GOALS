"""`goals template KIND`: a commented skeleton a person fills (design 2.1). It reads no data folder and holds no data."""

from . import contract
from .model import INPUT_KEYS

TEMPLATES = {
    "document": '''# goals-document/1: a guidance or strategy document. Fill the values; delete what does not apply.
# The ID, the date written and the hashes are given by `goals add`; do not write them here.
schema = "goals-document/1"
level = "strategic"          # strategic, operational or tactical (anything else is kept as other, with a note)
title = ""                   # the document title (one line, at most 1000 characters)
issuer = ""                  # the role or organisation that issued it
issued = ""                  # YYYY-MM-DD
review_date = ""             # YYYY-MM-DD; delete the line when there is none
body_file = ""               # a plain file name of a Markdown body in the same folder as this file; delete when none
replaces = ""                # DOC-NNNN of the document this one replaces; delete when none
''',
    "objective": '''# goals-objective/1: an objective an organisation commits to.
schema = "goals-objective/1"
statement = ""               # the objective in words (one line, at most 1000 characters)
level = "strategic"          # strategic, operational or tactical
parent_document = ""         # DOC-NNNN the objective comes from
parent_objective = ""        # OBJ-NNNN of the objective it serves; delete when none
replaces = ""                # OBJ-NNNN of the objective this one replaces; delete when none

[[measures]]
name = ""                    # what is measured
target = ""                  # the value that says it is met
observed = ""                # how it is observed
''',
    "line": '''# goals-line/1: a line of effort that groups objectives in order.
schema = "goals-line/1"
name = ""                    # the line of effort
objectives = ["OBJ-0001"]    # OBJ-NNNN in order, at most 50
end_state = ""               # the end state in words
replaces = ""                # LOE-NNNN of the line this one replaces; delete when none
''',
    "authority": '''# goals-authority/1: a ROLE (never a person's name) that may decide or approve. Who holds the role is private and is not
# written here.
schema = "goals-authority/1"
role = ""                    # the role, for example "Programme Director"
issued_by = ""               # DOC-NNNN of the document that gives the authority
valid_from = ""              # YYYY-MM-DD; delete when there is none
valid_until = ""             # YYYY-MM-DD; delete when there is none
delegable = false            # whether the authority may be delegated
replaces = ""                # AUT-NNNN of the authority this one replaces; delete when none

[[decisions]]
library = "clear"            # a family library token
gate = "approve"             # approve or two-person: an authority can only add caution, never lower a library's gate
scope = ""                   # text, or <token>:<id> references such as hunt:T1000
''',
}


def answer(kind, private=False):
    """(the answer, the exit code) of `template KIND`."""
    if not isinstance(kind, str) or kind not in TEMPLATES:
        document = contract.failure("template", "unknown-argument", f"kind must be one of: {', '.join(TEMPLATES)}",
                                    nearest=list(TEMPLATES), private=private)
        return document, contract.exit_of(document)
    body = TEMPLATES[kind]
    data = {"kind": kind, "keys": list(INPUT_KEYS[kind]), "text": body.rstrip("\n")}
    document = contract.answer("template", data, private=False)
    return document, contract.exit_of(document)
