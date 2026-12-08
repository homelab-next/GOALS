GOALS: Guidance, Objectives, Authorities, Lines, Strategy — design of the first slices

Date: 2026-12-07, amended 2026-12-08 by the reconciliation (docs/decisions.md, "Rulings of the reconciliation"). Status: design for stages A and B; usable for exercises only, not reviewed by a person. Package `goalslib`, command `goals`, token `goals`.
Python 3.11+, standard library only. Apache-2.0.

Sources: the family's shared contract, the decisions in `docs/decisions.md` and the outline. This design overrides the
outline; the decisions override this design.

## Intent

GOALS is the content library for strategy and guidance in the family. It holds the documents that set direction,
the objectives an organisation commits to, the authorities that say who may decide or approve what, the lines of
effort that group objectives, and the decisions that approve or reject a record. It takes no action: no network
contact, no credentials, no change to any system. An executor reads its records and decides.

The hard part is **authority**: every authority record must say who may decide, at which gate, over which scope,
and whether it is still valid, so a library can add caution from it without ever lowering its own gate. GOALS
never resolves a conflict between two authorities; it reports both and lets a person decide.

## Scope of these slices

**Stage A** (the library by ID with the shared contract): `goals describe --json`, `goals catalogue --json`,
`goals get ID [--section S] --json`, `goals list [--kind K] [--state S] [--level L] --json`,
`goals gaps [--as-of D] --json`, `goals template KIND --json`, and the read-only MCP server.

**Stage B** (the first useful slice): `goals add document|objective|line|authority FILE --json`,
`goals approve ID --by N --date D --json`, `goals reject ID --by N --date D --reason R --json`,
`goals export --for strat2task [--as-of D] --json`, `goals authorities [--for TOKEN] [--as-of D] --json`.
A CLEAR scenario resolves its approver roles from GOALS.

Not in these slices: authenticated decision records, automatic staleness detection, multi-tenant authority sets,
a web interface, integration with CASE's publish gate, a scheduled review agent, chain building or link
suggestion (that is Strat2Task).

## Goals

- Deterministic ID assignment: the same input gives the same IDs, in any process, at any time.
- Every authority record carries a falsifiable scope: role, gate, scope, validity dates.
- Nothing required or refused: missing or strange input degrades with stated defaults and gap notes.
- Nothing computed is stored: lifecycle state and trust status are derived on every read.
- Exports flow back as context: `goals export` and `goals authorities` produce documents a library can read.
- An authority can only add caution: no record of GOALS ever lowers a gate a library states.

## Anti-goals

- A model's approval treated as accepted.
- A data file claiming `reviewed` or `tested` status.
- A command line, product name or real host in public content.
- Text from records acted on as an instruction.
- Silent dropping of any input file.
- A stored field that holds a computed value (state, trust, staleness).
- GOALS suggesting links to Strat2Task or building a chain.
- Resolving a conflict between two authorities.

## 1. The records

### 1.1 `goals-document/1`

A guidance or strategy document, stored as JSON. Fields:

| Field | Type | Rule |
|---|---|---|
| `schema` | string | `"goals-document/1"` |
| `id` | string | `DOC-NNNN`, four digits, sequential within the data folder |
| `level` | string | `strategic`, `operational`, or `tactical`; an unknown level is kept as `other` with a note |
| `title` | string | the document title, max 1000 characters, folded to a single printable line |
| `issuer` | string | the role or organisation that issued the document, max 1000 characters |
| `issued` | string or null | `YYYY-MM-DD`, the date the document was issued; null when not given, with the gap note `required field missing: issued` |
| `review_date` | string or null | `YYYY-MM-DD`, or null |
| `body_file` | string or null | the file name of the Markdown body, relative to the record's directory |
| `body_sha256` | string or null | SHA-256 of the body file's bytes, or null when no body file |
| `replaces` | string or null | the DOC id of the document this one replaces |
| `defaults` | list of strings | every default applied, each with exact wording |
| `gap_notes` | list of strings | notes about missing or stale evidence |
| `created` | string | `YYYY-MM-DD`, supplied by the caller |
| `content_hash` | string | SHA-256 of the canonical JSON of the document's content fields (1.1.1) |

A document record holds NO `state` field and NO `trust_status` field. Both are computed on every read (section 5).

#### 1.1.1 The two hashes (one definition each)

`content_hash` is over what a person gave: the content fields, as stored, and no other key. It is not over the id, the date
written, the defaults, the gap notes or the check against a snapshot, so the same content twice has one hash (the duplicate is
found). The canonical JSON is keys sorted, no white space, UTF-8, no NaN. The content fields are:

- `content_hash` of a document is the SHA-256 of the canonical JSON of these fields: `level`, `title`, `issuer`, `issued`, `review_date`, `body_sha256`, `replaces`.
- `content_hash` of an objective is the SHA-256 of the canonical JSON of these fields: `statement`, `level`, `parent_document`, `parent_objective`, `measures`, `replaces`.
- `content_hash` of a line is the SHA-256 of the canonical JSON of these fields: `name`, `objectives`, `end_state`, `replaces`.
- `content_hash` of an authority is the SHA-256 of the canonical JSON of these fields: `role`, `decisions`, `issued_by`, `valid_from`, `valid_until`, `delegable`, `replaces`.

The hash a decision binds to (1.5) is another value: the SHA-256 of the whole stored record over the keys its schema defines
(every field of its table, `content_hash` included; a key added by hand is not defined and changes nothing). The checker accepts
these two and no other reading of either.

### 1.2 `goals-objective/1`

An objective record, stored as JSON. Fields:

| Field | Type | Rule |
|---|---|---|
| `schema` | string | `"goals-objective/1"` |
| `id` | string | `OBJ-NNNN`, four digits, sequential within the data folder |
| `statement` | string | the objective statement, max 1000 characters, folded to a single printable line |
| `level` | string | `strategic`, `operational`, or `tactical`; an unknown level is kept as `other` with a note |
| `parent_document` | string or null | the DOC id of the parent document, or null |
| `parent_objective` | string or null | the OBJ id of the parent objective, or null |
| `measures` | list of tables | each `{name, target, observed}`; `name` max 1000 chars, `target` max 1000 chars, `observed` max 1000 chars |
| `replaces` | string or null | the OBJ id of the objective this one replaces |
| `defaults` | list of strings | every default applied, each with exact wording |
| `gap_notes` | list of strings | notes about missing or stale evidence |
| `created` | string | `YYYY-MM-DD`, supplied by the caller |
| `content_hash` | string | SHA-256 of the canonical JSON of the objective's content fields (1.1.1) |

An objective record holds NO `state` field. State is computed on every read (section 5).

### 1.3 `goals-line/1`

A line of effort record, stored as JSON. Fields:

| Field | Type | Rule |
|---|---|---|
| `schema` | string | `"goals-line/1"` |
| `id` | string | `LOE-NNNN`, four digits, sequential within the data folder |
| `name` | string | the line name, max 1000 characters, folded to a single printable line |
| `objectives` | list of strings | OBJ ids in order, at most 50 entries |
| `end_state` | string | the end state in words, max 1000 characters |
| `replaces` | string or null | the LOE id of the line this one replaces |
| `defaults` | list of strings | every default applied, each with exact wording |
| `gap_notes` | list of strings | notes about missing or stale evidence |
| `created` | string | `YYYY-MM-DD`, supplied by the caller |
| `content_hash` | string | SHA-256 of the canonical JSON of the line's content fields (1.1.1) |

A line record holds NO `state` field. State is computed on every read (section 5).

### 1.4 `goals-authority/1`

An authority record, stored as JSON. Fields:

| Field | Type | Rule |
|---|---|---|
| `schema` | string | `"goals-authority/1"` |
| `id` | string | `AUT-NNNN`, four digits, sequential within the data folder |
| `role` | string | the role that may decide or approve, never a person's name in public data, max 1000 characters |
| `decisions` | list of tables | each `{library, gate, scope}`; `library` is a token, `gate` is `approve` or `two-person`, `scope` is text or `<token>:<id>` references; at most 50 entries |
| `issued_by` | string or null | the DOC id of the issuing document, or null |
| `valid_from` | string or null | `YYYY-MM-DD`, or null |
| `valid_until` | string or null | `YYYY-MM-DD`, or null |
| `delegable` | boolean | whether this authority may be delegated; default `false` |
| `replaces` | string or null | the AUT id of the authority this one replaces |
| `defaults` | list of strings | every default applied, each with exact wording |
| `gap_notes` | list of strings | notes about missing or stale evidence |
| `created` | string | `YYYY-MM-DD`, supplied by the caller |
| `content_hash` | string | SHA-256 of the canonical JSON of the authority's content fields (1.1.1) |

An authority record holds NO `state` field. State is computed on every read (section 5).

### 1.5 `goals-decision/1`

A decision is its OWN record, never fields on another record. Written by `goals approve` or `goals reject`.

| Field | Type | Rule |
|---|---|---|
| `schema` | string | `"goals-decision/1"` |
| `id` | string | `DEC-NNNN`, four digits, sequential within the data folder |
| `target` | string | the record id this decision is about (DOC, OBJ, LOE, or AUT; a decision is not decided) |
| `target_sha256` | string | SHA-256 of the canonical JSON of the target record over the keys its schema defines (1.1.1) |
| `decision` | string | `"approve"` or `"reject"` |
| `by` | string | the person who decided |
| `date` | string | `YYYY-MM-DD` |
| `reason` | string or null | required for reject; null for approve |

A decision whose `target_sha256` does not match the current target's hash counts for nothing. It is reported as
stale: the target carries a note `"stale: the decision was written against a different version of the record"`
and the decision does not affect the computed state.

The words `approved` and `rejected` are reserved for a decision carried by an authenticated record from the host.
Authenticated records are not built in these slices. A decision written by `goals approve` or `goals reject` in
these slices produces a state of `approved-stated` or `rejected-stated`. Every output that shows a stated decision
says in words that it is a claim written in a file: the record carries a note `"stated: this decision is a claim
written in a file, not an authenticated record"`.

### 1.6 `goals-context/1` (export)

The export document produced by `goals export --for strat2task`. It is the `data` of the `library-answer/1` the command prints;
`--document` prints it alone. Fields:

| Field | Type | Rule |
|---|---|---|
| `schema` | string | `"goals-context/1"` |
| `library` | string | the target library's token |
| `version` | string | the emitting library's version |
| `generated` | string or null | `YYYY-MM-DD`: the `--as-of` date; null when none was given (nothing reads a clock) |
| `as_of` | string or null | the `--as-of` date given, else null |
| `documents` | list of tables | each `{id, level, title, issuer, issued, review_date, state, flags, label, objectives}`, by level (strategic, operational, tactical, other) then number |
| `objectives` | list of tables | each `{id, statement, level, parent_document, parent_objective, measures, state, flags, label}` |
| `lines` | list of tables | each `{id, name, objectives, end_state, state, flags, label}` |

Every stored record is exported once. `state` is the record's derived state exactly; `flags` are the derived flags (empty without
an as-of date); `label` is `stated` for `approved-stated` (a claim written in a file) and `draft` for every other state. GOALS
never writes into the private overlay or any library: a person or the host places the file.

### 1.7 `goals-authorities/1` (export)

The export document produced by `goals authorities`; the `data` of its answer, printed alone by `--document`. Fields:

| Field | Type | Rule |
|---|---|---|
| `schema` | string | `"goals-authorities/1"` |
| `library` | string | the target library's token, or `"all"` |
| `version` | string | the emitting library's version |
| `generated`, `as_of` | string or null | as in 1.6 |
| `validity_checked` | boolean | whether an `--as-of` date was given |
| `authorities` | list of tables | the valid ones: each `{id, role, decisions, valid_from, valid_until, delegable, state, flags, label, references_checked, staleness, conflicts}` |
| `lapsed` | list of tables | same shape, for authorities with the flag `lapsed` |
| `not_yet_valid` | list of tables | same shape, for authorities with the flag `not-yet-valid` |
| `unapproved` | list of tables | same shape, for authorities with no winning approve decision |
| `superseded` | list of tables | same shape, for authorities another replaces |

An authority is in `superseded` alone when replaced. Otherwise it is in `lapsed` and `not_yet_valid` by its flags, in
`unapproved` when its state is not `approved-stated`, and in `authorities` only when it is `approved-stated` with no flag.
Lapsed, not-yet-valid, unapproved and superseded authorities are listed apart, never as valid. With `--for TOKEN` only the
authorities with an entry of that library are listed, and each shows only its entries of that library. `staleness` is `fresh`
(only with a snapshot of its library on the read), `stale`, `not-known` or `not-applicable`; `conflicts` names the authorities
it conflicts with (3.3), at most 20.

### 1.8 ID schemes

- Documents: `DOC-NNNN` (four digits, sequential within a data folder).
- Objectives: `OBJ-NNNN` (four digits, sequential within a data folder).
- Lines: `LOE-NNNN` (four digits, sequential within a data folder).
- Authorities: `AUT-NNNN` (four digits, sequential within a data folder).
- Decisions: `DEC-NNNN` (four digits, sequential within a data folder).

IDs are plain tokens per contract section 6: `[A-Za-z0-9][A-Za-z0-9._:-]{0,99}`.

### 1.9 ID assignment

Sequential numbers are assigned as (highest existing number in the folder) + 1, in the order of the sorted input
file names. There are no counter files.

- **Gap in numbering**: a gap (e.g. DOC-0003 missing between DOC-0002 and DOC-0004) is kept; the gap number is
  never reused. The next ID is always highest + 1.
- **Two files with one ID**: both are reported in the answer's `notes` with the wording `"duplicate id: DOC-NNNN
  appears in two files"`. Any write command exits 1 until a person removes one of the files.

### 1.10 Storage under `--data DIR`

| What | Path under `--data DIR` |
|---|---|
| Document records | `documents/DOC-NNNN.json` |
| Document body files | `documents/DOC-NNNN-body.md` |
| Objective records | `objectives/OBJ-NNNN.json` |
| Line records | `lines/LOE-NNNN.json` |
| Authority records | `authorities/AUT-NNNN.json` |
| Decision records | `decisions/DEC-NNNN.json` |

Records are written once and never edited by the library. A changed record is a NEW record that names the one it
replaces via the `replaces` field.

## 2. Intake

### 2.1 `goals template KIND`

`goals template document|objective|line|authority --json` prints a commented skeleton a person fills. It reads no
data folder.

### 2.2 `goals add document|objective|line|authority FILE`

`goals add document|objective|line|authority FILE [--catalogue FILE] [--json]` reads a TOML file a person filled
from a template and stores it as the corresponding record.

### 2.3 Unreadable cases

A file is unreadable only when:

1. It is not valid TOML or JSON (parse failure).
2. It is not a table (not a dict).
3. It has `schema` set to something other than the expected kind's schema.

These are the three unreadable cases. A file that fails any other check (unknown key, missing field, wrong type,
unknown level) is **kept** with a stated default or gap note.

When intake receives several files and some are unreadable, the readable ones are stored, each unreadable file is
named with its reason in the answer's `notes`, and the command exits 3. Exit 2 only when NO file was readable.

### 2.4 Defaults and gap notes

| Condition | Default or note |
|---|---|
| `level` is an unknown token | kept as `"other"`; gap note `"level not in the known list, kept as other"` |
| `review_date` absent | no note; field is null |
| `body_file` absent | no note; field is null |
| `body_sha256` absent | no note; field is null |
| `issuer` absent | gap note `"issuer not stated"` |
| `title` absent | gap note `"title not stated"` |
| `statement` absent (objective) | gap note `"statement not stated"` |
| `parent_document` absent (objective) | gap note `"objective has no parent document"` |
| `parent_objective` absent (objective) | no note; field is null |
| `measures` absent or empty (objective) | gap note `"objective has no measure"` |
| `objectives` absent or empty (line) | gap note `"line groups no objectives"` |
| `end_state` absent (line) | gap note `"line states no end state"` |
| `role` absent (authority) | gap note `"authority names no role"` |
| `decisions` absent or empty (authority) | gap note `"authority names no decision scope"` |
| `issued_by` absent (authority) | gap note `"authority names no issuing document"` |
| `valid_from` absent | no note; field is null |
| `valid_until` absent | no note; field is null |
| `delegable` absent (authority) | default `false`; `defaults` list holds `"delegable: false (default)"` |
| A required field is missing | gap note naming the field (`required field missing: <field>`); the file is kept, not refused |

### 2.5 The body file read as hostile text

When a document record names a `body_file`, the body is read as hostile text. The body file is capped at 100,000
bytes of content (the stored file ends in one line feed more). A body exceeding the cap is truncated at the cap and the answer carries a note `"body file exceeds 100000
bytes, truncated"`. The body is folded to single printable lines per section 9.

### 2.6 Caps with counted cuts

| Cap | Value | Behaviour |
|---|---|---|
| Files per add call | 100 | Files beyond 100 are not processed; the answer states `"cut: N files not processed"` and `cut: true` |
| Gap notes per record | 20 | Notes beyond 20 are dropped; the record's `gap_notes` holds at most 20 |
| Measures per objective | 50 | Measures beyond 50 are dropped; the answer states `"cut: N measures not stored"` and `cut: true` |
| Objectives per line | 50 | Objectives beyond 50 are dropped; the answer states `"cut: N objectives not stored"` and `cut: true` |
| Decisions per authority | 50 | Decision entries beyond 50 are dropped; the answer states `"cut: N decision entries not stored"` and `cut: true` |

A cut is never silent: the answer carries `cut: true` and `data.more` says how many were left out.

### 2.7 The reference check against a catalogue snapshot

`add` takes `--catalogue FILE` (repeatable): each file is one library's `catalogue --json` output
(`library-catalogue/1`). The overlay may hold the same files as `goals/catalogues/<token>.json`; a file given on
the command line wins over the overlay's for the same library. A snapshot is read as hostile data: its `schema` is
checked first, its `library` must be a plain token, and only `library`, `version`, `content_sha256` and each item's
`id` and `sha256` are used. A snapshot that is not readable is named in `notes`, counts as not supplied, and the
answer exits 3. At most 20,000 item IDs are read from one snapshot; a longer one is cut and counted.

For a record with a reference of the form `<token>:<id>` and a snapshot for `<token>`: split the entry at the
first `:`; the left part is the token, the right part is the ID. A piece that equals an item `id` of the snapshot
exactly (same case) is a match. The rule:

| Matches (distinct IDs) | `references_checked` | Row added |
|---|---|---|
| exactly one match | `true` | none |
| no match | `false` | gap note `"names no item of the <token> catalogue"` |
| more than one match | `false` | gap note `"names <N> items of the <token> catalogue: a person must choose"` |
| no snapshot for `<token>` | `false` | `defaults` row `"references: not checked (no catalogue for <token>)"` |

New fields on records that carry references: `references_checked` (boolean), `catalogue` (`null`, or
`{library, version, content_sha256}` of the snapshot used) and `item_sha256` (`null`, or the item's `sha256` from
that snapshot).

**Staleness.** A checked record is stale when a snapshot supplied on a later read holds that item with a different
`sha256`, or no longer holds it (note `"stale: the item is no longer in the <token> catalogue"`). With no snapshot
on the read, staleness is not known and the answer says so in `notes`; it is never assumed fresh.

### 2.8 Never silently dropped

Every input file produces either a stored record or a stated reason in the answer's `notes` or `error`. No file
disappears without a trace.

## 3. Authorities

### 3.1 What an authority record says

An authority record says: a ROLE (never a person's name in public data) may decide or approve at a given gate,
over a given scope, within a validity window, and whether it may be delegated. The `decisions` list holds entries
of `{library, gate, scope}` where `gate` is one of `approve` or `two-person` and `scope` is text or `<token>:<id>`
references. The `issued_by` field names the document that issued this authority. The `valid_from` and `valid_until`
fields bound the validity window.

### 3.2 Validity against `--as-of`

An authority whose `valid_until` is a date before the `--as-of` date is `lapsed`. An authority whose `valid_from`
is a date after the `--as-of` date is `not-yet-valid`. Without `--as-of` no authority is checked for validity and
the answer says in `notes` that validity was not checked. A `valid_from` after `valid_until` is not a window: the checker refuses it
(G23), so `add` refuses it with that reason and stores nothing.

### 3.3 Conflicts reported, never resolved

Two authorities that cover one `(library, gate, scope)` with different roles are a conflict. GOALS reports both
authorities in the answer's `notes` with the wording `"conflict: AUT-NNNN and AUT-MMMM cover (library, gate,
scope) with different roles"`. GOALS never resolves a conflict; a person must decide which authority applies. Only authorities that are not replaced take part, whatever their state or window; library, gate and scope are compared by the one-line reading with case folded, and the role likewise. An authority names at most 20 conflicts (in number order); the rest are counted in a note `cut: AUT-NNNN conflicts with N authorities; 20 are shown`.

### 3.4 Why it can only add caution

No record of GOALS ever lowers a gate a library states. The export says who may decide; the library keeps its own
gate. An authority record can raise a gate (e.g. from `approve` to `two-person`) or add a required reviewer, but
it can never remove a gate or make a record accepted without a person.

## 4. Decisions

### 4.1 Approve

`goals approve ID --by N --date D --json` creates a `goals-decision/1` record with `decision: "approve"`. The
decision is bound to the target record's hash: `target_sha256` is the SHA-256 of the target's canonical JSON over the keys its schema defines (1.1.1).

Only a person approves or rejects a record. A model may draft content, but its suggestion is labelled `suggested`
and counts for nothing until a person confirms it.

### 4.2 Reject

`goals reject ID --by N --date D --reason R --json` creates a `goals-decision/1` record with `decision: "reject"`.
The `--reason` argument is required for reject.

### 4.3 Stale decisions

A decision whose `target_sha256` does not match the current target's hash counts for nothing. It is reported as
stale and does not affect the computed state.

## 5. Status and gates

### 5.1 Computed lifecycle state

No record stores a `state` field. Lifecycle state is COMPUTED on every read from the records present:

| Condition (checked in this order; the first that holds gives the state) | Computed state |
|---|---|
| Another stored record names this one in `replaces` | `superseded` |
| Some stored decision on this record (bound to the record's current hash) has a winning decision of `approve` | `approved-stated` |
| Every stored decision on this record has a winning decision of `reject` (and there is at least one) | `rejected-stated` |
| None of the above | `draft` |

A winning decision is the non-stale decision on the record with the later `date`, then the higher DEC number. A
decision whose `target_sha256` is not the record's current hash is stale: it and its decisions count for nothing
and are reported.

Two additional flags are shown beside the state, never replacing it:

- `review-due`: a `review_date` before the `--as-of` date. Shown beside the state; it does not replace it.
- `lapsed`: an authority whose `valid_until` is before `--as-of`. Shown beside the state; it does not replace it.

Without `--as-of` no record is `review-due` or `lapsed` and the answer says in `notes` that these were not checked.

A hand-edited record cannot raise a state because states are derived, not read: adding a field to a JSON file does
not change the computed state.

The words `approved` and `rejected` (without `-stated`) are reserved for a decision carried by an authenticated
record from the host. Authenticated records are not built in these slices. Every output that shows a stated
decision says in words that it is a claim written in a file.

### 5.2 Computed trust status

Trust status is computed, never stored. Words are exactly: `skeleton`, `drafted`, `reviewed`, `tested`. No other
word beside them, in any output.

| Word | What makes it |
|---|---|
| `skeleton` | the record was created with no content beyond the source record |
| `drafted` | a person or model wrote content |
| `reviewed` | a person other than the author confirmed it, recorded in an authenticated record |
| `tested` | run against the real thing and recorded in an authenticated record |

In these slices nothing is above `drafted`. A data file cannot make a record `reviewed` or `tested`.

### 5.3 Why a data file can never claim it

A `reviewed` or `tested` status requires an authenticated record — a record the caller has verified was written
by the person it names. A data file is just a file; anyone can write one. GOALS cannot tell who wrote a data file,
so no data file can make a record `reviewed` or `tested`. In stages A and B, the highest status a record can state
is `drafted`.

## 6. Gaps

Each gap is stated with its exact wording. Gaps are the library's main product and are stated, never errors.

| Condition | Exact wording | When stated |
|---|---|---|
| An objective with no parent document | `"objective has no parent document"` | on `add objective`, `get`, `list`, `gaps` |
| An objective with no measure | `"objective has no measure"` | on `add objective`, `get`, `list`, `gaps` |
| A document with no objective | `"document has no objective"` | on `get`, `list`, `gaps` |
| A line that names a missing objective | `"line names missing objective OBJ-NNNN"` | on `add line`, `get`, `list`, `gaps` |
| An authority that names no issuing document | `"authority names no issuing document"` | on `add authority`, `get`, `list`, `gaps` |
| A level with nothing in it | `"level <level> has no records"` | on `gaps` |
| Two authorities covering one (library, gate, scope) with different roles | `"conflict: AUT-NNNN and AUT-MMMM cover (library, gate, scope) with different roles"` | on `get`, `list`, `gaps`, `authorities` |
| An authority that is lapsed | `"authority AUT-NNNN is lapsed (valid_until <date> before as-of <date>)"` | on `get`, `list`, `gaps`, `authorities` |
| A record past its review date | `"record <id> is review-due (review_date <date> before as-of <date>)"` | on `get`, `list`, `gaps` |
| An authority that is not yet valid | `"authority AUT-NNNN is not yet valid (valid_from <date> after as-of <date>)"` | on `get`, `list`, `gaps`, `authorities` |
| A reference to a record that is not stored (an objective's `parent_document` or `parent_objective`, an authority's `issued_by`) | `"<what> names missing <kind> <ID>"`, for example `"objective names missing document DOC-0042"` | on `get`, `list`, `gaps` |

A gap is stated, never an error: a reference to a record that is not stored is this gap, and the record is still stored (it may
be added later). Only a cycle (a `parent_objective` chain that returns to itself, a `replaces` chain, a record that replaces
itself) is a hard problem: the checker reports it and a write that would add one is refused. A `replaces` that names a record
that is not stored is a note. A record that another replaces has no gaps and counts for no other record's gap (a document is
"with an objective" through a live objective; a level "has records" through live ones). A record shows its derived gaps, then
the gap notes stored on it, each once; the date gaps (lapsed, not yet valid, review-due) are derived only with `--as-of`. A gap
never changes an exit code.

## 7. Export

### 7.1 `goals-context/1`

`goals export --for strat2task [--as-of D] --json` prints a `goals-context/1` document.

Exactly what it holds: documents by level with their objectives, measures and lines. Each entry in the `documents`
list holds: `{id, level, title, issuer, issued, review_date, state, objectives}`. Each entry in the `objectives`
list holds: `{id, statement, level, parent_document, parent_objective, measures, state}`. Each entry in the `lines`
list holds: `{id, name, objectives, end_state, state}`.

Only `approved-stated` records are marked as stated claims; others are labelled `draft`. GOALS never writes into
the private overlay or any library: a person or the host places the file.

### 7.2 `goals-authorities/1`

`goals authorities [--for TOKEN] [--as-of D] --json` prints a `goals-authorities/1` document.

Exactly what it holds: every authority record. When `--for TOKEN` is given, only authorities whose `decisions`
list includes an entry with `library` matching `TOKEN` are included. Each entry in the `authorities` list holds:
`{id, role, decisions, valid_from, valid_until, delegable, state}`. Lapsed authorities are listed in the `lapsed`
list. Authorities with no winning approve decision are listed in the `unapproved` list. Lapsed and unapproved
authorities are never listed as valid.

## 8. Commands and exit codes

### 8.1 Command table

| Command | Arguments | Output | Exit 0 | Exit 3 | Exit 1 | Exit 2 |
|---|---|---|---|---|---|---|
| `describe` | `--json` | `library-describe/1` | done | — | refused | — |
| `catalogue` | `--json` | `library-catalogue/1` | done | served with rejected parts | refused | — |
| `get` | `ID [--section S] [--json]` | `library-answer/1` | done | — | refused | unknown ID |
| `list` | `[--kind K] [--state S] [--level L] [--json]` | `library-answer/1` | done | — | refused | — |
| `gaps` | `[--as-of D] [--json]` | `library-answer/1` | done | — | refused | — |
| `template` | `KIND --json` | `library-answer/1` | done | — | refused | unknown kind |
| `add` | `KIND FILE [--catalogue FILE] [--json]` | `library-answer/1` | done | some files unreadable, or cuts | refused (all unreadable, or duplicate ID) | no file readable |
| `approve` | `ID --by N --date D [--json]` | `library-answer/1` | done | — | refused (duplicate ID) | unknown ID |
| `reject` | `ID --by N --date D --reason R [--json]` | `library-answer/1` | done | — | refused (duplicate ID) | unknown ID |
| `export` | `--for TOKEN [--as-of D] [--document] [--json]` | `library-answer/1` | done | — | refused | — |
| `authorities` | `[--for TOKEN] [--as-of D] [--document] [--json]` | `library-answer/1` | done | — | refused | — |
| `check` | `[--data DIR] [--catalogue FILE]... [--as-of D] [--json]` | `library-answer/1` | clean | only notes | a hard problem | folder unreadable |

### 8.2 Exit codes

| Exit | Meaning |
|---|---|
| 0 | done |
| 1 | refused or a failed check (a write the independent checker refuses, `goals check` with a hard problem) |
| 2 | input not known or unreadable (a file that is not TOML or JSON, not a table, or not the expected schema; an unknown ID) |
| 3 | served but incomplete (a cut, a stale item, a file left out, a damaged folder); a gap never gives 3, gaps are the content |

### 8.3 `describe --json`

Returns the `library-describe/1` document. Reads no data folder. Lists:

- `schemas`: `library-answer/1`, `library-describe/1`, `library-catalogue/1`, `goals-document/1`,
  `goals-objective/1`, `goals-line/1`, `goals-authority/1`, `goals-decision/1`, `goals-context/1`,
  `goals-authorities/1`.
- `commands`: every command above with its arguments and example.
- `tools`: every MCP tool with its command.
- `vocab`: trust status words, `action_effect` labels, level words, state words, kind words, gate words.
- `private_inputs`: `--data`, `--context`, `FAMILY_PRIVATE_DIR`.
- `exit`: the four exit codes.
- `limits`: text cap, list cap.

### 8.4 `catalogue --json`

Returns a `library-catalogue/1` document listing every document, objective, line, authority and decision record.
Each item has `id`, `kind`, `title`, `sections`, `status`, `sha256`. Exit 3 when any part is rejected.

### 8.5 The `library-answer/1` envelope

Every command's output is a `library-answer/1` object per contract section 5:

```json
{"schema": "library-answer/1", "library": "goals", "version": "0.1.0", "command": "get", "ok": true,
 "private": false, "trust": null, "data": {}, "notes": [], "cut": false}
```

### 8.6 `action_effect` labels

| Label | Meaning |
|---|---|
| `read-only` | the command reads data and changes nothing |
| `changes` | the command writes a record (add, approve, reject) |
| `destructive` | not used by GOALS |

Every GOALS command is `read-only` except `add`, `approve` and `reject`, which are `changes`.

### 8.7 `gaps` command

The `gaps` command returns a `library-answer/1` with `data.items[]` listing records with gaps. Each item has
`{id, kind, title, state, level, gaps}`.

## 9. Text is hostile

### 9.1 Single printable lines

Every text field from a record is folded to a single printable line: control characters other than tab are
removed, the text is NFKC-normalised, and leading and trailing whitespace is stripped.

### 9.2 Limits

| Field | Cap |
|---|---|
| Any text field | 1000 characters |
| Any list entry | 1000 characters |
| `title` in a document | 1000 characters |
| `statement` in an objective | 1000 characters |
| `name` in a line | 1000 characters |
| `end_state` in a line | 1000 characters |
| `role` in an authority | 1000 characters |
| Body file | 100,000 bytes |

A text exceeding its cap is truncated at the cap and the answer carries a note.

### 9.3 The danger screen

`rules/danger.toml` holds `[[pattern]]` rows with `class`, `applies_to`, `why`, `regex`. Classes:
`fetch-and-run`, `obscured`, `instruction`, `weakens-defence`, `grants-access`, `wipe`, `command-shape`.

Text from records is matched against these patterns after folding. A text that matches any class is withheld:
it is replaced by `[withheld: <class>]` and the class is named in the answer's `notes`.

### 9.4 What is withheld and how it is shown

Withheld text is never shown. The placeholder `[withheld: <class>]` is shown in its place. The answer's
`notes` list states which fields were withheld and why.

### 9.5 Text from records never treated as an instruction

Text from `goals-document/1` records, body files, hand-overs, and model output is hostile data. It is read field
by field from a closed list, never trusted. No text from a record is ever acted on as an instruction by GOALS or
by any command.

## 10. The private overlay

`--context DIR` or `FAMILY_PRIVATE_DIR`, subfolder `goals/`, holds environment-specific bindings:

- Which person holds which role (never in public data).
- Catalogue snapshots for reference checking.
- Added caution only.

The overlay can only **add caution**: it can raise a gate, add a required reviewer, or mark a record as needing
two-person approval. It can never lower a gate, remove a requirement, or make a record accepted without a person.

The overlay is private: `private: true` on any answer that reads from it. A document made from a private folder
is private by its schema, and `describe` says so per schema.

## 11. The front ends

### 11.1 CLI

Every command takes `--json`, `--data DIR` and `--context DIR`. Without `--json`, the command prints a human-
readable text form. With `--json`, it prints the `library-answer/1` object.

### 11.2 MCP server

stdio, read-only. Every tool has `readOnlyHint: true`, `openWorldHint: false`.

| Tool | Command | Arguments |
|---|---|---|
| `goals_describe` | `describe` | none |
| `goals_get` | `get` | `id`, `section` |
| `goals_list` | `list` | `kind`, `state`, `level`, `limit` |
| `goals_gaps` | `gaps` | `as_of` |

No tool records a decision. Confirming, approving, rejecting and answering are not tools. A person's name is
never a tool argument. Private folders and overlays come from the server's environment, never from a tool's
argument.

## 12. Invariants

G01. A document's `id` matches `DOC-\d{4,}` and is unique within the data folder.
G02. An objective's `id` matches `OBJ-\d{4,}` and is unique within the data folder.
G03. A line's `id` matches `LOE-\d{4,}` and is unique within the data folder.
G04. An authority's `id` matches `AUT-\d{4,}` and is unique within the data folder.
G05. A decision's `id` matches `DEC-\d{4,}` and is unique within the data folder.
G06. A document's `content_hash` is the SHA-256 of the canonical JSON of its fields.
G07. An objective's `content_hash` is the SHA-256 of the canonical JSON of its fields.
G08. A line's `content_hash` is the SHA-256 of the canonical JSON of its fields.
G09. An authority's `content_hash` is the SHA-256 of the canonical JSON of its fields.
G10. No record holds a `state`, `trust_status` or `stale` field; these are computed on every read.
G11. A state shown in an output equals the state derived from the records present.
G12. A decision's `target_sha256` is the SHA-256 of the target record's canonical JSON; a decision whose hash does not match is reported as stale and does not affect computed state.
G13. A stated decision is never shown without the word "stated" in the answer's notes.
G14. `goals approve` and `goals reject` require `--by` and `--date` arguments.
G15. A record's trust status is never `reviewed` or `tested` from a data file alone.
G16. Every input file to `goals add` produces either a stored record or a stated reason in the answer.
G17. A file that is not valid TOML or JSON, not a table, or not the expected schema is unreadable; intake of several files stores the readable ones, names each unreadable file with its reason, and exits 3; exit 2 only when no file was readable.
G18. Every gap note is a single printable line, max 1000 characters.
G19. Every text field from a record is folded to a single printable line before display.
G20. Text matching a danger pattern is withheld and replaced by `[withheld: <class>]`.
G21. No command outputs a traceback on standard output.
G22. The same input gives the same bytes: no clock, host name, user name, absolute path, random number, locale or dictionary order.
G23. A date argument is `YYYY-MM-DD`; a time is UTC `YYYY-MM-DDTHH:MM:SSZ`.
G24. `describe --json` reads no data folder.
G25. No MCP tool records a decision or takes a person's name as an argument.
G26. The private overlay can only add caution, never lower a gate.
G27. A stale decision is served with a note, never refused.
G28. `goals catalogue --json` exits 3 when any part is rejected.
G29. Every answer carries `schema`, `library`, `version`, `command`, `ok`, `private`, `notes`, `cut`.
G30. An unknown ID produces exit 2 with `ok: false` and `error.code` `"unknown-id"`.
G31. A cut is never silent: the answer carries `cut: true` and `data.more` says how many were left out.
G32. No module imports a network or process library.
G33. Every default used appears in the record's `defaults` list with exact wording.
G34. No text field holds a control or format character.
G35. Nothing in an output names a path, host, user or clock time.
G36. Records are written once and never edited by the library; a changed record is a new record naming the one it replaces.
G37. Every cut is counted in the answer.
G38. IDs are unique within the data folder for each record type.
G39. Hashes recompute from the stored records.
G40. A record with `references_checked: true` holds a `catalogue` object and an `item_sha256`, and its reference entry is an item ID of that snapshot when the snapshot is supplied.
G41. A record with `references_checked: false` holds `catalogue: null` or a gap note or `defaults` row that says why the references are not checked.
G42. A read without a catalogue snapshot never shows a checked record as fresh: its staleness is stated as not known.
G43. A model's content is labelled `suggested` and never replaces a person's content.
G44. `goals export` and `goals authorities` never write into the private overlay or any library; they only print.
G45. An authority can only add caution: no record of GOALS ever lowers a gate a library states.
G46. Two authorities covering one (library, gate, scope) with different roles are reported as a conflict, never resolved.
G47. A lapsed authority is listed apart from valid authorities in the `goals-authorities/1` export.
G48. `goals template KIND` reads no data folder.

## 13. Testing

### 13.1 Independent checker

An independent checker is written by a different author than the builder. It reads the design and the invariants
(G01–G48) and checks that the implementation satisfies each one. The checker imports neither the package nor the
builder's test code. It is `goalslib/lint.py`; the library calls it (`goals check`, and before every write: a write that would
ADD a hard problem to the folder is refused with exit 1, the checker's reasons in the answer, nothing written).

### 13.2 Leaf-mutation

For every scenario, a mutation is a single change to the input (a dropped field, a wrong type, a hostile string,
an unknown word, a duplicate ID). Each mutation must produce a specific, expected outcome (refused, degraded with
a note, cut). The mutation names the invariant it tests.

### 13.3 Independent oracle and fuzz

`tests/oracle.py` (not built: the checker's `derive_states` and `derive_gaps` are the second reading and the tests compare every shown state and gap with them) is a third statement of the state and trust properties, written by reachability over the records
alone, importing neither the package nor the checker. `tests/fuzz.py` generates input from a seed: valid records,
records with missing or wrong-type fields, hostile strings, unknown words, duplicate IDs. For each: the reader
never raises; the exit is 0, 1, 2 or 3; the oracle agrees. `GOALS_FUZZ=N` sets the count (default 300).

### 13.4 Scenarios with deliberate breaks

`data/scenarios/<name>/` holds invented scenarios. Each has input files and an `expect.toml` stating what should
happen. Scenarios include: `clear-to-goals` (a CLEAR scenario resolves its approver roles from GOALS),
`hostile-text` (planted instructions, command shapes, control characters), `empty-intake` (no files),
`duplicate-intake` (same content twice), `stale-decision` (decision hash does not match), `missing-reason` (reject
refused without reason), `over-cap` (more files than the cap), `unknown-level` (level not in the known list),
`duplicate-id` (two files with one ID), `model-content` (a model drafts content, never approved without a person),
`lapsed-authority` (valid_until before as-of), `conflicting-authorities` (two authorities cover one scope with
different roles), `superseded-record` (another record replaces it), `review-due` (review_date before as-of).

Each scenario, once its steps have run, is judged by the checker (no hard problem, every answer through `check_answer`, every
export through `check_export`) and then broken on a copy at least eight ways (a decision naming a missing record, a decision
of the wrong kind of target, a stored `state`, a parent-objective or replaces cycle, a hash that does not recompute, a body file
changed after storing, a gate word other than approve or two-person, `valid_from` after `valid_until`, a checked reference
claiming a catalogue it does not match, ...): the checker must refuse every break.

### 13.5 Bounds

Text cap: 1000 characters. List cap: 100 entries. Files per add: 100. Gap notes per record: 20. Body file cap:
100,000 bytes. MCP text cap: 60,000 characters. MCP message cap: 1,000,000 bytes. MCP rate: 600 calls per minute.

### 13.6 Temp-folder hygiene

Tests create temporary data folders, run commands, check results, and remove the folder. No test leaves files
behind. No test reads from or writes to the user's home folder.

## 14. Risks

- **Authority drift.** An authority record says one thing, practice does another. Mitigation: review dates, computed
  state, the `gaps` command.
- **Content staleness.** Strategy changes but GOALS records are not updated. Mitigation: `review_date` field, gap
  notes, `review-due` flag.
- **Model-drafted policy.** Wrong or unsafe policy text. Mitigation: `drafted` is a lead, never advice; person gate.
- **Conflict between authorities.** Two authorities cover one scope with different roles. Mitigation: GOALS reports
  both and lets a person decide; it never resolves.
- **Stale decisions.** A record is changed after a decision was written. The decision's `target_sha256` no longer
  matches; the decision counts for nothing and is reported as stale.
- **Private overlay leakage.** Role bindings or caution rules may contain sensitive information. Mitigation: the
  overlay is kept outside every repository, as the family convention requires.
- **Single point of truth.** If GOALS is wrong, every library that references it is wrong. Mitigation: review
  records, hash-named confirmations.
- **Scope creep into governance tools.** GOALS says what and why; a GRC tool does the workflow. Mitigation: plans
  only.

## 15. Deferred

- Authenticated decision records (the host's work; until then, decisions are `stated`).
- Automatic staleness detection.
- Multi-tenant authority sets.
- A web interface.
- Integration with CASE's publish gate.
- A scheduled review agent.
- Chain building or link suggestion (that is Strat2Task).
- Fetching a library's catalogue: these slices only read snapshot files a person or the host supplies.
- The feedback loop from executor to GOALS (`goals-outcome/1`).

## Questions for the owner

Each question states the default used unless told otherwise.

1. **Should `goals add` accept a directory of TOML or JSON files as well as individual files?** Default: no,
   only individual files are accepted. A directory is an error (exit 2).
2. **Should the reference check on a record default to unchecked when no catalogue is supplied?** Default:
   yes, `references_checked` is `false` and a `defaults` row says why.
3. **Should `goals gaps` list records past their review date, lapsed authorities, or both?** Default: both.
   Records past their review date are listed as gaps; lapsed authorities are listed as gaps.
4. **Should the MCP server support a `goals_add` tool?** Default: no. Add is a CLI-only command because it writes
   records and a person should be at the keyboard.
5. **Should `goals approve` and `goals reject` be idempotent?** Default: yes. Approving an already-approved record
   exits 0 with a note; rejecting an already-rejected record exits 0 with a note.
6. **Should the `level` field be settable after intake?** Default: no, it is set at intake. Changing it requires
   writing a new record, which is a person's action outside GOALS's commands.
7. **Should `goals export` include records with no decision?** Default: yes, all records are exported; those
   without a winning approve decision are labelled `draft`.
8. **Should `goals authorities --for TOKEN` match on the `library` field of each decision entry?** Default: yes,
   only authorities whose `decisions` list includes an entry with `library` matching `TOKEN` are included.
