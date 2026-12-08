# GOALS: decisions

Date: 2026-12-07. These override the outline where they differ. The design (docs/design.md) is built on them.

- Package `goalslib`, command `goals`, token `goals`. Python standard library only. Apache-2.0. The library takes no action: it records and prints.
- GOALS holds CONTENT; Strat2Task is the chain engine. GOALS never checks or builds a chain and never suggests links: it serves records and exports.
- Records, each written once and never edited (a change is a NEW record naming the old one in `replaces`):
  `goals-document/1` (ID `DOC-NNNN`: a guidance or strategy document: `level` strategic/operational/tactical, title, issuer, issued date,
  `review_date`, and its body as a Markdown file beside the record named by `body_file` with `body_sha256`: the body is hostile text, capped in size),
  `goals-objective/1` (`OBJ-NNNN`: statement, level, parent document, optional parent objective, measures: each a name, a target and how it is observed),
  `goals-line/1` (`LOE-NNNN`: a line of effort: name, the objectives it groups in order, the end state in words),
  `goals-authority/1` (`AUT-NNNN`: a ROLE (never a person's name in public data), what it may decide or approve: a list of
  `{library, gate, scope}` where `gate` is a family gate word `approve` or `two-person` and `scope` is text or `<token>:<id>` references; `issued_by`
  document; `valid_from`, `valid_until` or null; whether it may be delegated),
  `goals-decision/1` (`DEC-NNNN`: a person approves or rejects ONE record, bound to that record's hash).
  IDs are the highest existing number plus one; a gap is never reused.
- Nothing computed is stored. State is derived on every read: `draft`, `approved-stated`, `rejected-stated`, `superseded`, `review-due` (a
  `review_date` before the `--as-of` date; shown beside the state, it does not replace it), `lapsed` (an authority whose `valid_until` is before
  `--as-of`). A typed name proves nothing: `approved` waits for an authenticated record from the host, not built in these slices.
- Gaps are the library's main product and are stated, never errors: an objective with no parent document, an objective with no measure, a document
  with no objective, a line that names a missing objective, an authority that names no issuing document, a level with nothing in it, two authorities
  that cover one (library, gate, scope) with different roles (reported for a person, never resolved by the library).
- An authority can only ADD caution: no record of GOALS ever lowers a gate a library states. The export says who may decide; the library keeps its gate.
- Exports (printed, never written into another library or the overlay; a person or the host places the file):
  `goals export --for strat2task [--as-of D]` prints `goals-context/1` (documents by level with their objectives, measures and lines; only
  `approved-stated` records are marked as stated claims, others are labelled `draft`); `goals authorities [--for TOKEN] [--as-of D]` prints
  `goals-authorities/1` (role, gate, scope, validity: lapsed and unapproved ones are listed apart, never as valid).
- Intake: `goals add document|objective|line|authority FILE` reads a TOML file a person filled from a template (`goals template KIND` prints it);
  reading Word, PowerPoint or PDF is Strat2Task's importer and is NOT in GOALS. A reference `<token>:<id>` is checked against a catalogue snapshot
  with EXACTLY the rule of LEARN's design section 4.6.
- From the earlier material reuse the strategy, objective and measure fields by kind; authorities as records are new.
- The private overlay already exists as one private repository for the family; GOALS reads only its `goals/` subfolder: which PERSON holds which
  role (never in public data), catalogue snapshots, added caution only. Real content lives in the owner's data folder (`--data DIR`).
