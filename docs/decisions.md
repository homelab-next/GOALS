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

## Rulings of the reconciliation

Made 2026-12-08 when the library (stages A and B), the independent checker (`goalslib/lint.py`), the shipped examples and the design
were set side by side. The design is amended where these say so; docs/notes.md says who was wrong in each (K1 to K20) and folds the
builder's 30 points and the checker's 21 into one list. Each has a test in tests/test_rulings.py.

- K1. `content_hash` is the SHA-256 of the canonical JSON of the content fields of design 1.1.1 (what a person gave), and only those.
- K2. A decision's `target_sha256` is the SHA-256 of the whole record over the keys its schema defines. One definition; a decision bound to anything else is stale.
- K3. A gap never changes an exit code (`gaps` exits 0); exit 3 is a cut, a stale item, a file left out or a damaged folder.
- K4. `gaps` lists lapsed, not-yet-valid and review-due records against an as-of date; without one it says they were not checked.
- K5. A reference to a record that is not stored (`parent_document`, `parent_objective`, `issued_by`) is the gap `<what> names missing <kind> <ID>`; the record is stored. Only a cycle (a parent-objective chain, a replaces chain, a record that replaces itself) is a hard problem. A `replaces` naming nothing stored is a note.
- K6. Conflicts: authorities that are not replaced, whatever their state or window; at most 20 named for one authority, the rest counted in a `cut:` note. A superseded record has no gaps and counts for no other record's gap.
- K7. An export is the `data` of a `library-answer/1`; `--document` prints it alone. The checker accepts both.
- K8. `goals-authorities/1` has `not_yet_valid` and `superseded` lists beside `authorities`, `lapsed` and `unapproved`.
- K9. `generated` is the as-of date or null: nothing reads a clock.
- K10. `--for TOKEN` keeps the authorities with an entry of that library and prints only those entries.
- K11. An `issued` that was not given is null with the gap note `required field missing: issued`.
- K12. The body cap is 100,000 bytes of content and the one final line feed. A byte that is not UTF-8 is stored as a replacement of three bytes, so the stored content is cut at the cap too.
- K13. `valid_from` after `valid_until` is refused by the checker; `add` refuses it with that reason, nothing stored.
- K14. A `<token>:<id>` is a reference when the token is a family token or a snapshot was given for it.
- K15. A record shows its derived gaps, then its stored gap notes, once each. An `add` names only the gaps of its design row.
- K16. Only `data.text`, the text form of a section, holds line feeds.
- K17. `gaps` carries the stated note when it shows a stated state.
- K18. A checked record is shown `fresh` only with a snapshot of its library on the read.
- K19. A gap that depends on another record (a line naming a missing objective, a dangling reference) is never stored on the record.
- K20. The MCP server limits tool calls to 600 a minute (the one clock it reads); the 601st is refused as `rate-limited`.
- Every write is checked by the independent checker before it is kept: the folder as it would be after the write is checked, and a write that would ADD a hard problem is refused with exit 1, the checker's reasons in the answer, nothing written. A problem the folder already had is not the write's. `goals check` runs the checker over a folder.

## Decided 2026-12-08: GOALS reads Strat2Task; the export toward Strat2Task is retired

The owner reversed the direction. GOALS now comes AFTER Strat2Task in the main loop: `goals phase` reads Strat2Task's phase
document, the owner's lines of effort and operation and a period, and hands back the goals for the period (`docs/phase-spec.md`).
`goals export --for strat2task` and its schema `goals-context/1` are retired: the command and its tests are removed (this is the
one removal of the change). `goals authorities` stays: authorities, who may decide what by role, are GOALS's reference content and
are shown in the phase document too. The record commands (add, template, approve, reject, list, get, gaps, check) stay as they were.
The independent checker (`goalslib/lint.py`) is not changed: it can still judge a `goals-context/1` document, nothing makes one.
