# GOALS: notes from the build

## Reconciliation: one list of points

The builder's 30 points (below) and the checker's 21 (further below) were set side by side on 2026-12-08. They agree now; where
they did not, the ruling is in docs/decisions.md (K1 to K20) and the design is amended. Who was wrong:

| Point | Outcome |
|---|---|
| Builder 2, checker 1 and 2 (the two hashes) | K1, K2. The checker was wrong: it hashed every field and accepted three readings of the decision hash. The library was right. |
| Builder 5, design 8.1 against 8.2 (gap exit) | K3. The design contradicted itself; the library's 0 stands. |
| Builder 7, checker 10 (the gap wordings, not-yet-valid) | K4. The design was silent; the library's wording is now in design 6. The checker had no not-yet-valid gap. |
| Checker 8 (a reference to nothing is a problem) | K5. The checker was wrong against decisions.md: a gap. A cycle is a problem, and the library did not refuse one: now every write is checked, so it does. |
| Builder 9, checker 9 and 11 (conflicts, live records) | K6. The checker counted superseded records and had no cap. The library was right. |
| Builder 11, checker 19 (shape of an export) | K7 to K10. The library was right; the checker's keys, `generated` and `--for` entries were wrong. `--document` is added. |
| Builder 12 (lists) | K8. Design 1.7 lacked two lists. |
| Checker 12 (a required key missing) | K11. The library stores `issued` null with a gap note. The checker required a date. |
| Checker 17 (body files) | K12. Both were off by the final line feed; the library also let a bad byte grow the body. |
| Builder 7 (window) | K13. The library stored an inverted window with a note; the checker's G23 wins. |
| Builder 13, checker 16 (reference form) | K14. The checker knew family tokens only. |
| Checker 20 (answers) | K15 to K18. The checker compared gaps to the derived ones only, refused line feeds in the text form, and had no snapshot on a read. The library was missing the stated note on `gaps`. |
| Builder 26 | The independent checker is built (`goals check`, the write guard); `tests/oracle.py` is not (the checker's `derive_states` and `derive_gaps` are the second reading); the MCP rate limit is built (K20); the scenarios hold the breaks the checker refuses. |
| Builder 27 | A gap is exit 0; the other defaults stand. |
| Builder 1, 3, 4, 6, 8, 10, 14 to 25, 28 to 30; checker 3 to 7, 13 to 15, 18, 21 | Agree; they stand as written below. |

## Design points settled while building

Where `docs/design.md` is silent, contradicts itself or cannot be built as written, the cautious reading was built. Each point
is listed here; the design is not edited. `docs/decisions.md` overrides the design, and the family rulings of LEARN (R1 to R21) are
applied where the same question arises (second table below).

1. **The winner rule (5.1).** The row "every stored decision has a winning decision of reject" is read as: the winning decision
   decides. The non-stale decision with the later date (then the higher DEC number) wins; an `approve` winner gives
   `approved-stated`, a `reject` winner `rejected-stated`; no non-stale decision gives `draft`.
2. **Two hashes (K1, K2; design 1.1.1).** `content_hash` (1.1 to 1.4, G06 to G09) is over the content a person gave, as read: document `level, title,
   issuer, issued, review_date, body_sha256, replaces`; objective `statement, level, parent_document, parent_objective, measures,
   replaces`; line `name, objectives, end_state, replaces`; authority `role, decisions, issued_by, valid_from, valid_until,
   delegable, replaces`. Not the ID, the date written, the notes or the check against a snapshot, so the same content twice is found
   as a duplicate. A decision's `target_sha256` (1.5, G12) is the hash of the whole record over the keys its schema defines (R1),
   so a key added by hand changes no hash and no state, and a changed record makes its decisions stale. A `content_hash` that does
   not recompute is a note on read (exit 3) and a hard problem for the checker.
3. **`created`.** `add` takes `--date` (the design's command line omits it, but `created` is "supplied by the caller" and nothing
   reads a clock). `approve` and `reject` take `--date`; `get`, `list`, `gaps`, `export` and `authorities` take `--as-of`.
4. **Without `--as-of`** no flag is checked and the answer says so (5.1), in `get`, `list`, `gaps` and `export`; `authorities`
   says "validity was not checked" and has `validity_checked: false`.
5. **Gaps are exit 0.** 8.2 says exit 3 is "served but incomplete (... a gap)" while 8.1 gives `gaps` exit 0 and 6 says gaps are
   "never errors". Built: a gap in a record never changes the exit code; exit 3 is a damaged folder, a stale decision, reference or
   body, a cut, or an unreadable file.
6. **Which gaps are stored.** Gap notes that follow from a field (2.4: no parent document, no measure, no role, ...) are stored on
   the record at `add` and also derived on every read, shown once. `line names missing objective` and the new wordings that depend
   on other records are never stored (the objective may be added later); `add line` states them in its answer only.
7. **Gaps the design needed but did not word.** `<what> names missing <kind> <ID>` (an objective's parent document or parent
   objective, an authority's issuing document, that is not stored); `authority AUT-NNNN is not yet valid (valid_from <date> after
   as-of <date>)`; `library token not in the known list, kept as written`; `name not stated`
   (a line); `body file is not there`; `stale: the body file differs from its body_sha256`. All in `model.py`.
8. **Superseded records** have no derived gaps and no row in `gaps` (their flags are still shown by `get`), and a document is
   "with an objective" only through a live (not replaced) objective.
9. **Conflicts.** Compared on the library token, gate and scope text and the role, each read as one line with case folded, over
   all authorities that are not replaced, whatever their state or window (a person decides which applies, so nothing is hidden).
   The wording is literal: `(library, gate, scope)`. An authority names at most 20 conflicts in `gaps` and `authorities`; the rest
   are counted in a `cut:` note.
10. **Levels.** `level <level> has no records` counts documents and objectives that are not replaced, for the three known levels
    only. A level not given is `other` with a `defaults` row (`level: other (default)`), for an unknown and for an absent level.
11. **The export documents are the `data` of a `library-answer/1`** (8.1 says the command's output is `library-answer/1`; 1.6 and
    1.7 describe the documents). `--for` accepts only `strat2task`; another token is exit 2. `generated` is the `--as-of` date, or
    null (no clock). Every record is exported with its exact `state`, `flags` and `label` (`stated` for `approved-stated`, else
    `draft`, as 7.1 says, even for a rejected or replaced one: the state beside it says which). Entries also carry `flags`.
12. **`goals-authorities/1`.** (design 1.7, K8) Added lists `not_yet_valid` and `superseded`, and per entry `flags`, `label`, `references_checked`,
    `staleness`, `conflicts`. An authority is in `authorities` (valid) only when it is `approved-stated`, not replaced and, with
    an `--as-of` date, not lapsed or not yet valid. It is in each list it belongs to (a lapsed and unapproved one is in both).
    `--for TOKEN` keeps the authorities with an entry of that library and prints only those entries.
13. **The reference check (2.7).** References are only in a scope (the only text of a record that names an item of another
    library). `<token>:<id>` is a reference when the token is a family token or a snapshot was given for it (so `note:this` is
    text). The table's "more than one match" is read per token: several references of one token that are items of its snapshot.
    A record holds one `catalogue` and one `item_sha256`, so references to two libraries are not checked
    (`references: not checked (references to N libraries: a record holds the check of one)`). The record stores no item ID: on a
    later read the item is the one the scope names, found again.
14. **The body file.** `body_file` in the input is a plain file name beside the TOML file (a path is left out with a note). The
    source is cut at 100,000 bytes (the exact note `body file exceeds 100000 bytes, truncated`, and the answer is a cut). The stored
    body is not "folded to single printable lines" (9.1 would destroy Markdown): it is UTF-8 (bad bytes replaced), line ends as one
    line feed, a tab a space, format and control characters out, one final line feed; `body_sha256` is of the stored bytes. Each line
    is one printable line and screened when shown, at most 1,000 lines. Hash and file are checked on every `get`.
15. **Input.** TOML, else JSON. `schema` may be absent; when present it must be the kind's. `id`, `created`, `content_hash`, `state`,
    `trust_status` in an input are unknown keys: ignored and named.
16. **Authority entries.** A `gate` that is not `approve` or `two-person` (so `none`, which would lower a gate) or a `library` that is
    not a plain token, or an empty scope, drops the entry with a count (an authority can only add caution, G45).
17. **Trust.** `skeleton` for a record that holds none of its content, else `drafted`; never above (5.3).
18. **Idempotent decisions (question 5).** The same word by the same name (one-line reading, case folded) as the winning decision
    writes nothing and exits 0 with a note; the same word by another name is a second claim and is written.
19. **Replaced records** are refused by both `approve` and `reject` (exit 1): a decision on one counts for nothing.
20. **Refusals.** `reject` without a reason is a refusal (exit 1, "refused"), not a command-line error; a blank `--by` is exit 2. A
    decision (DEC-NNNN) cannot be decided (exit 2).
21. **`goals/roles.toml`** is `[roles]` then `"Role" = ["Name"]`. A stored authority lets a role approve a kind when it is not
    replaced, valid on the decision's `--date`, with an entry of library `goals` and a gate word whose scope names the kind or the
    record. Details in `docs/context.md`. With the file there and no authority, no one can be named (the first records are made
    without it).
22. **Dry run.** Without `--data` the shipped examples are read and nothing is written; the IDs shown are those it would take.
23. **The hook.** `check_before_write(folder_view)`: a dict of the place of each file in the data folder to its text, as it would be
    after the write (the planned files included); called once per writing command that really writes (not a dry run, never a read);
    problems are cut to one line each and refuse the write (exit 1, nothing written).
24. **`list`** lists decisions too (kind `decision`, `standing` in place of `state`); `--state` is one of the four states.
25. **G43** (a model's content is labelled `suggested`): nothing in these slices takes content from a model, so there is nothing to
    label; the scenario `model-content` shows that content which says it is approved stays `draft` until a person approves.
26. **Not built that the design lists.** `tests/oracle.py` (13.3; see the table above); the scenario files `expect.toml` (the steps and expectations are one
    `scenario.toml`; the breaks of a stored folder are in `goalslib/breaks.py`). The scenarios do not include `empty-intake`, `over-cap` and `duplicate-id`: they are tests (`test_intake`,
    `test_bounds`, `test_store`).
27. **Questions for the owner** are built at their stated defaults: a directory is not read (exit 2, "not a regular file"); no
    `goals_add` tool; `level` is not settable after intake; every record is exported; `gaps` lists review-due and lapsed records.
28. **Wording.** The notes say "no as-of date was given", not `--as-of`: the danger screen reads a word that starts with two dashes
    as the shape of a command, and the library's own wordings must pass it.
29. **A measure** with no name is dropped with a count; a stored `issued` that is absent is null (the schema says string).
30. **MCP** builds the library on each call (the `as_of` argument changes what is derived); `goals_get`, `goals_list` and
    `goals_gaps` take `as_of`; `goals_find` is `list` with a query.

## Family rulings applied (LEARN's R1 to R21)

| Ruling | Applied in GOALS |
|---|---|
| R1 content_hash over named fields | point 2 |
| R4 `gap_notes` and `defaults` stored on the record; an absent key reads as empty | `store.SPECS`, point 6 |
| R5 a tab is white space folded to one space | `text.one_line`; the body too (point 14) |
| R13 words matched by the one-line reading, case folded | level, library, gate, role, scope, names |
| R15 the machine's paths are not output; a path a record holds is data | `test_rulings` |
| R17 a cut that a note names makes `cut: true`, counted in `data.more` | `contract.answer`, `intake` |
| R18 a stated word shown is never without the stated note | `serve`, `export` |
| R19 the decision answer's `target_state` is not the decision's own state | `decide` |
| R20 a refusal or a withheld file name says what was withheld | `intake`, `decide` |
| R21 a text imitating `[withheld: ...]` is withheld as `obscured` | `danger` |
| deciders list | `goals/roles.toml` (point 21) |
| write once, atomically; no `--data` is a dry run; `--date` required | `write`, `cli` |
| overlay reads only `goals/`, adds caution only, marks answers private | `context`, `docs/context.md` |

# GOALS: notes

## Checker: invariants and how each is checked

The checker is `goalslib/lint.py`. "Records" means `check_folder` over the stored folder; "answer" means `check_answer`;
"export" means `check_export`; "not checkable" says why. A hard problem is only a break of something the design says
plainly; every other oddity is a note.

| G | Checked | How, or why not |
|---|---|---|
| G01-G05 | records | id shape `PREFIX-\d{4,}`, id equals the file name, one id in two files is a problem (also G38) |
| G06-G09 | records | `content_hash` recomputed over the defined keys but itself; a body file's `body_sha256` is checked under G06 |
| G10 | records | `state`, `trust_status`, `stale` at any depth of a record |
| G11 | answer, export | every `state` shown equals `derive_states`; flags equal the derived flags (only with an as-of); gaps listed equal `derive_gaps` |
| G12 | records, answer | a decision names one stored record and its hash; a mismatch is a stale NOTE; derived state ignores it |
| G13 | answer | a stated decision or `-stated` state shown needs the word "stated" in the notes; `approved`/`rejected` never shown |
| G14 | records | a stored decision holds `by` and `date`; reject has a reason, approve has null. The command-line arguments themselves are not checkable (no command is run) |
| G15 | records, answer | no stored trust field (G10); a trust word shown is one of the four and never `reviewed`/`tested` |
| G16 | not checkable | a property of the intake command; a stored record leaves no trace of a refused input |
| G17 | not checkable | exit codes and intake of several files are behaviour of `add` |
| G18 | records | at most 20 gap notes, each at most 1000 characters |
| G19 | records, answer | text caps; a stored text not one folded NFKC line is a NOTE; a shown placeholder is exactly one class |
| G20 | answer, records | a shown text holding `[withheld:` is exactly `[withheld: <class>]` of the seven classes; a stored text imitating it is a NOTE. `rules/danger.toml` is not in the design's text, so the patterns are not checkable |
| G21 | answer | the text of an answer holds no traceback; what a process writes to standard output is not checkable |
| G22 | answer (part) | no path, host, user or clock time in an answer; same bytes for same input, locale, dictionary order: not checkable without running the library |
| G23 | records, answer | every date `YYYY-MM-DD` and real; `valid_from` not after `valid_until`; the as-of argument; a clock time in an answer is a G35 problem |
| G24 | not checkable | behaviour of `describe` |
| G25 | not checkable | the MCP server's tool list is not in a data folder |
| G26 | export (part) | an export names no person (`by` of a decision); the overlay is not in the folder, so "only adds caution" is not checkable there |
| G27 | answer | a stale decision, or a record with one, shown without a stale note; "never refused" is a behaviour |
| G28 | not checkable | exit code of `catalogue` |
| G29 | answer, export | the envelope keys and types; the keys of an export |
| G30 | answer (shape) | `ok: false` holds `error` with `code` and `message`, no `data`; the exit 2 itself is not checkable |
| G31, G37 | answer, records | `cut: true` needs `data.more` at least 1; `data.more` or a "cut:" note with `cut: false` is a problem; a stored list over its cap is a problem (G37) |
| G32 | not checkable here | the checker never imports a network or process library, and `test_lint_independent` asserts that of the checker; the library's own modules are another suite's |
| G33 | records | a defaults row has the design's wording, and `delegable: false (default)` needs `delegable` false; the gap notes the record's own content implies are expected, a gap note the content does not show is noted |
| G34 | records, answer | a control or format character (a tab or newline included) in any stored text; in a body file any such character but newline |
| G35 | answer, export | no path (data folder, working folder, home, temp), host, user, or clock time |
| G36 | records | `replaces` exists, is of the same kind, is not itself, no cycle. "Written once, never edited" leaves no trace in a folder: not checkable (a decision going stale is the trace) |
| G38 | records | as G01-G05 |
| G39 | records | as G06-G09 and the decision binding of G12 |
| G40 | records | checked: a catalogue object, an `item_sha256`, a reference naming that library, and with the snapshot exactly one reference an item of it, its sha equal |
| G41 | records | unchecked: `item_sha256` null; a catalogue object needs a row saying why; a reference with no row is a NOTE |
| G42 | answer, records | a checked record shown needs a note about staleness; with a later snapshot the stale cases are notes |
| G43 | not checkable | nothing in a record says who wrote it, so `suggested` has nothing to be checked against |
| G44 | export (part) | every stored record is exported exactly once; "only prints, never writes" is behaviour |
| G45 | export, records | gate words only `approve` or `two-person`; an exported gate equals the stored one and `two-person` is never shown as `approve` |
| G46 | derive_gaps | each pair of authorities that cover one (library, gate, scope) with different roles gives the conflict gap on both; never resolved |
| G47 | export | a lapsed, not-yet-valid or unapproved authority is never in the valid list; lapsed ones are in `lapsed` |
| G48 | not checkable | behaviour of `template` |

Also not checkable: that an authority's `role` is a role and not something shaped like a person's name. The design says
"never a person's name in public data" and gives no shape that tells one from a role. The only check is on an export,
which must not hold the `by` of any stored decision.

## Checker: design points

Each is a place the design is silent or contradicts itself, and the reading taken.

1. **Which JSON a decision's hash binds to (K2).** One value: the hash of the whole record over the keys its schema defines. A decision bound to the content hash, to the hash of every key or to anything else is stale (a note), and derived state ignores it.
2. **What `content_hash` covers (K1).** The content fields of design 1.1.1 and no other key. A mismatch is a problem (G06 to G09). An unknown key changes nothing and is a note.
3. **State table rows 2 and 3.** "Some decision has a winning decision of approve" and "every decision has a winning decision
   of reject" read as one winner: the non-stale decision with the later date, then the higher number. Approve wins, reject
   wins, no non-stale decision is `draft`. A decision with a word other than approve/reject counts for nothing.
4. **Superseded.** Another record of the same kind names it in `replaces`; it wins over any decision.
5. **Flags.** `review-due` only on a document (only it has `review_date`); `lapsed` and `not-yet-valid` only on an authority;
   shown beside the state, also on a superseded record. Without an as-of none is shown.
6. **`derive_states` shape.** `{id: {"state": s, "flags": [...]}}` for documents, objectives, lines and authorities; decisions
   have no state.
7. **Gaps that are not errors.** A line naming a missing objective is a gap, never a note: an objective may be added later,
   so even the stored gap note is not compared with it. The other record gaps (no parent document, no measure, no issuing
   document) are expected as gap notes in the stored record, a NOTE when absent.
8. **A reference to nothing (K5).** A `parent_document`, `parent_objective` or `issued_by` that names no stored record is a GAP (`<what> names missing <kind> <ID>`); only a `parent_objective` cycle is a problem. A line's missing objective is a gap too, never stored. A `replaces` naming nothing stored is a note; a `replaces` of itself, of another kind, or in a cycle is a problem.
9. **Which records the gaps count (K6).** A record another replaces has no gaps and counts for none: a document is "with an objective" through a live objective, a level "has records" through live ones, and a superseded authority is outside the conflict check.
10. **Gaps with an as-of (K4).** `derive_gaps` lists lapsed, not-yet-valid and review-due only with an as-of date; they are flags beside the state as well.
11. **A conflict** is between authorities whose roles differ after the one-line reading and case folding; library, gate and
    scope are compared the same way. One conflict gap is listed on both authorities, once per pair.
12. **Missing keys.** The tables define every field, so a stored record without one is a problem, unless a gap note names the
    field (the design: a missing required field is kept with a gap note), then a note. `defaults`, `gap_notes` and the
    three reference fields are optional (family ruling).
13. **Wrong level.** A level outside strategic/operational/tactical/other is a note (kept with a default). `other` expects the
    gap note "level not in the known list, kept as other".
14. **ID digits.** The tables say four digits, G01-G05 say `{4,}`: four or more are accepted, no note.
15. **Gate words.** Compared exactly (the design does not say "folded"); anything else in an authority is a problem. A library
    token not in the family's list is a note.
16. **Reference form.** A reference in a `scope` is `<token>:<id>` where the token is a family token; the id is the longest run
    of id characters, minus one trailing dot. A checked record names one catalogue; with its snapshot supplied exactly one
    reference must be an item. A snapshot with other content than the record names makes the mismatch stale, not a problem.
17. **Body files.** Over 100,000 bytes, not UTF-8, missing, a name that is not a plain file name, or a hash that differs are
    problems; a body not named `DOC-NNNN-body.md`, shared by two documents, or named by none is a note. Only `\n` is allowed
    among control characters; a tab in a body is a problem by the family ruling's wording.
18. **Duplicate ids** are a problem (the design: any write exits 1 until a person removes one), not just a note.
19. **Exports.** `goals-context/1`: a record's `state` is its derived state or `draft`; `approved-stated` only when derived;
    every stored record appears once. `goals-authorities/1`: not-yet-valid has no list of its own, so it must not be among the
    valid and may sit in `lapsed` or `unapproved`; a superseded authority may sit anywhere; without an as-of the `lapsed` list
    must be empty. An export may be the document or a `library-answer/1` holding it in `data`.
20. **Answers.** `gaps` lists the levels with nothing in them as a string in `data` or `notes` (they are not records); items
    carry `id`, `gaps`. The reserved words `approved` and `rejected` are a G13 problem wherever shown as a state.
21. **Stored text not folded** (leading space, doubled space, not NFKC) is a note: the design's fold removes control
    characters and strips, and the family ruling folds white space on reading.

## Phase: points settled while building

Where contract 17 (revision 2; revision 3 is "Following revision 3" below) or `docs/phase-spec.md` was silent, awkward or in conflict with a rule that was already here. In the
order met. The points marked **designer** are for whoever owns the contract or Strat2Task.

- **A period has no home in GOALS's schema.** `goals-line/1` has `name`, `objectives`, `end_state`, `replaces`; nothing holds a
  period, and the spec's "the period, in GOALS's record schema" has no record to be in. Settled: the optional key `period` of a
  line record (the owner's words), and `--period TEXT`, the period for a line that has none. A period that moves must have a cause
  among the inputs (17.5): a line record that now says it is one (`record`). (Revision 2 did not apply a period changed only by
  `--period`, which cites no input, and said so in `GAP-period-kept`; revision 3 makes `--period` an argument that is the cause
  `argument`: see "Following revision 3".) A period cannot be taken from the owner's text either: a proposal's `becomes.kind` must be an item kind of the module,
  and a period is no item. Only lines are made from text.
- **A line names GOALS's own objectives, not the chain's.** `objectives` holds `OBJ-nnnn` (and `goals check` flags anything else);
  the chain's IDs are `O-nn` and `E-nn`. Settled: the optional key `takes_in` of a line record, the IDs of the objectives and
  effects of the chain it takes in. It is read by `phase` only; `goals add` keeps its closed list of keys and `goals check` notes
  both keys as unknown ("it changes no hash and no state"), because the independent checker may not change. A line made by `add`
  therefore holds neither; the owner's automation writes them (`goalslib/data/phase-examples/inputs/lines`). The schema has no field
  that says a line is of effort or of operation: one assumption (`ASM-line-kind`) says so.
- **One goal for each effect.** The spec says "for each objective or effect a line names, one goal ... text built from the effect's own
  statement, measure copied from the effect". An objective has no statement of its own that a goal can state and no measure
  (Strat2Task hands none on), so an objective a line names stands for its current effects; the goal rests on the effect and its
  objective(s). An objective is "under a goal" when a goal rests on it or on one of its effects. An objective named that has no
  effect is a gap on the line.
- **The exact template of a goal's words** is `By the end of {period}: {statement}` (`By the end of the period (not given): ...` with no
  period). The goal's ID is `GOAL-` and the line's ID and the effect's ID: `GOAL-LOE-0001-E-01`. Registry shape
  `GOAL-LOE-[0-9]{4,}-[OE]-[0-9]{2,}`.
- **An upstream item retired cannot retire a goal (designer).** 17.5 says an item is retired when the input it rested on is handed in
  again and no longer holds it, and the checker (17.8) refuses an `upstream-item` retirement whose input still holds the item. But
  Strat2Task never drops an item: a retired item stays in its document, in state `retired`. So the retirement of a goal for a
  retired chain item can never be cited. Settled: the goal stays current and a `proposed` row (`P-RET-<goal>`, cause `upstream-item`)
  asks a person; an accept retires it with the decision as the cause. The spec's "an upstream item retired retires the goal" is met
  by that decision, not automatically. A line record that no longer names the effect, or a replaced line, does retire a goal
  (cause `record`).
- **A record no person confirmed is not relied on.** (Revision 2 read Strat2Task's `Status` shown row; revision 3 reads its state.) An
  effect that is `proposed` or `retired` gives no goal and is a gap on the line.
- **Reading Strat2Task's real document (designer).** What was awkward: (1) what each item concerns and its parents are only in `detail`,
  a `key=value;key=value` text (`up=O-01;concerns=hunt:T1053.005,scheduled tasks`) that no contract names; `Concerns` split on a comma
  breaks for a plain word that holds one. (2) The `Status` is only a shown text. (3) An item has one `group`; a second parent is only in
  `up=`. (4) An objective carries no measure and no target: a goal can rest on an objective only through its effects. (5) The items
  rest on the folder (`rests_on` names the strategy folder's hash), so nothing in the document says which version of a record an
  effect came from: a changed statement is found only because the goal made from it differs. (6) The legend item `WORD-read` and the
  strategy and task items are skipped. (7) `phasedoc.parse` and the checker accept the document; the shipped example needed nothing
  changed. (8) Tasks' own `concerns` (`clear:T1053.005`) are not carried: a goal carries the effect's, and PLANS reads the tasks in the
  Strat2Task document it is handed beside this one.
- **Authorities.** An authority's scope is prose. A goal is covered when an entry about the library `goals` names the goal, its line or an
  item of the chain it rests on (as a word of the scope), or says `goal` or `goals`; no scope is read otherwise. An authority handed in
  is taken as in force unless its dates, against the day of `made_at` (never a clock), say lapsed or not yet valid (`ASM-authority`):
  GOALS's own `approve` and `reject` decisions are not read here (`goals authorities` says the stated state). An authority that
  decides nothing about goals is not shown (`unused`, not a fault). A change of a goal's `Decides` is cited to the authority record.
- **Decisions on a proposed row.** A decision that rejects a proposed row about an existing item (a retirement or a lesson) removes the
  row and leaves the item; a reject of a current item with no row retires it; an accept of a retirement row retires; an accept of a
  lesson row is `nothing-to-change` (the library cannot apply a changed wording) and removes the row.
- **A record cause must name the member's hash,** not the folder's: the checker finds a record by its own hash and ID. A goal rests on
  the line record by `{member hash, LOE-nnnn}`; a folder handed in again with the record changed changes nothing about the goal's hash
  (the item hash holds IDs only).
- **`read` rows for a lesson.** LEARN's document names who an item is for in `detail` (`addressed_to:goals ...`): LEARN's convention,
  not the contract's, and what is read. A lesson item's own ID is the `read` row's ID. A proposal that names no goal (or chain item of
  a goal) is a gap; a lead or look is one `read` row, `nothing-to-change`.
- **Gaps printed twice (designer).** Revision 2 printed a gap for a person in section 2 and again in section 5; revision 3 prints it once
  (see "Following revision 3").
- **HUB's registry lists the kind `goal`** (revision 3), with `line` and `authority`; `describe --json` `phase.id_shape` equals it.
- **The MCP server's `clean` takes line feeds out of a text**, which would flatten the document; the `goals_phase` text is cleaned line
  by line. A phase document is an object: a record is written to a temporary file, read as a file would be, and the folder removed.
- **An EVAL ledger and an outcome** edit no goal. A recorded value or a ledger row for a goal's measure is shown beside the goal (see
  "Following revision 3"); any other is `unused` (not a fault): an outcome goes to EVAL.
- **Existing tests touched, each with a reason.** `test_export.py` (the export tests are removed with the command; one test says the
  command is gone); `test_rulings` k7, k9, r18, `test_danger`, `test_cli_read`, `test_intake`, `test_fuzz`, `support.py` (the export is no
  longer one of the commands they drive); `test_bounds` (its one export bound is removed with the command); `test_mcp` and
  `test_cli_read` (six tools, not five); `test_docs` (HUB's contract text, copied unchanged, names a drive path as an example of what must
  not appear); `contract_shapes.json` (the retired export answer and the `goals-context/1` schema leave; nothing else is lost).
- **Two screens.** A complete first cycle of two goals takes 48 lines of sections 1 to 5; ten goals on five lines with two authorities take
  73 (a table row wraps to two or three lines). A test holds that ten goals fit two screens.
- **The examples** (`goalslib/data/phase-examples`, made by `tests/make_phase_examples.py`): see "Following revision 3" for the line counts
  and what cycle 2 carries forward.

## Phase: following revision 3

The vendored spine (`goalslib/spine`), its registry file and `docs/contract-17.md` are HUB's at revision 3, byte for byte; the
equality tests run again (HUB beside) and `describe --json` says `part17_revision: 3`. HUB's registry now lists the kind `goal`
(`GOAL-LOE-[0-9]{4,}-[OE]-[0-9]{2,}`) with `line` and `authority`; a test holds `describe`'s id shapes to it. The suite is 529 tests,
none skipped, HUB and Strat2Task beside.

What changed:

- **Reading Strat2Task.** Parents come from the item key `under` (every item above; the strategy is dropped, only `O-` and `E-` IDs are
  kept) and what an item concerns from the key `concerns`; no `detail` string is read any more (`parse_detail` and every `up=`,
  `concerns=` and `effect=` reading are gone). A record no person confirmed is in state `proposed`: no goal rests on it and the
  assumption `ASM-upstream-proposed` names it (it replaces the `Status: suggested` reading). An item in state `retired` is the cause of a
  goal's proposed retirement (`P-RET-<goal>`, cause `upstream-item`, which revision 3 accepts): the caution is kept, a person decides.
  The Strat2Task fixtures are its regenerated examples, copied (a test holds them equal where Strat2Task is beside).
- **A goal carries `concerns` and `under` as fields.** `concerns` is the sorted list of what its effect concerns (an entry that is not
  a `<library>:<id>` or a plain word is left out and `ASM-concerns-dropped` says so, because the checker refuses it), `under` is its line,
  `group` the same. `detail` is not used by any item; the goal's effect is read from its own ID. The `Concerns` shown label is gone.
  A LEARN item is "for goals" by its `shown` label `For` (LEARN's own `detail` is no longer read).
- **`--period` is an argument.** It is in `arguments` (`{"period": ...}`) where some item took its period from it, and is the cause
  `{kind: "argument", name: "period"}` of a change it alone made; a period from a line record keeps the record as the cause; with no
  `--period` and no line period an item keeps its period. The gap "a period changed only by --period has no cause" is gone.
- **`beside`.** A `phase-outcome/1` that records a value (`values`) for the measure a goal carries is shown beside that goal as
  `Recorded` (`<date>: <indicator> = <value>`); an EVAL ledger row whose `item` is that measure or the goal as `Scored`, with the row's
  citable ID (`<row>#<key>` where keyed). The rows are carried by later cycles, never in `shown`, never in the hash, never a `changes`
  row (a test hands each in and compares every goal's hash). A record that names no measure or goal here stays `unused`, not a fault.
  The old note that an outcome or a ledger is "not shown beside a goal" is replaced by this.
- **Two causes.** A change with two causes (an upstream statement changed and the period moved) has the first as `cause` and the other in
  `also` (tested). Section 5 holds only gaps not for a person; the spine prints the rest once.
- **Examples.** Regenerated by running the library (byte-compared). Cycle 1 (Strat2Task's cycle 1, two lines, two authorities, a period):
  63 lines, 2 goals, 6 items, no gap, `arguments` `{period}`. The degraded one (the chain and the owner's text): 65 lines, no goal, 3
  gaps, a proposal waiting. Cycle 2 (its own document, Strat2Task's cycle 2 with a task retired, a LEARN-shaped document, a decision, and
  now an outcome and a ledger row beside the first goal): 95 lines. Carried forward in cycle 2: 5 of the 6 items keep their `sha256` and
  state (the sixth, a goal, is retired by the decision, the one change); the task retired upstream and the two records beside change no
  goal; one lesson waits as a proposal; 22 of the 38 non-blank lines of the first document's text appear again (the rest: the new gap, the
  change, the proposal, the beside line and the first-document name). Every document passes HUB's independent checker alone and with its
  inputs, with `--registry` the vendored file, and the whole kit including `beside-does-not-edit-an-item`.
- **`docs/phase-document.md`** is the hand-off for PLANS.
- **Existing tests touched, each with its reason** (none loosened; `goalslib/lint.py` is unchanged): the Strat2Task fixtures and the fuzz chain
  are written in the new shape (`under`, `concerns`, state `proposed`); the tests that read `detail`, the `Concerns` label or `Status:
  suggested` now read the fields and the state; the test that a period given only by `--period` is kept and said is replaced by the
  argument tests; the test that a ledger never appears beside a goal is replaced by the beside tests; the registry tests say the kind
  `goal` is listed; the kit test runs every rule of HUB's kit (it had a list of revision 2).

What was still awkward in reading Strat2Task's document:

- **`under` holds the strategy and, for an effect, only its objective.** A goal's "Rests on" is the effect and its objective, so the
  strategy ID is filtered out by shape (`O-`/`E-`); an objective under a parent objective has the parent in `under`, which makes an
  objective "covered" by a goal under its child. Nothing says which of `under` is the nearest except `group`, which is not read (it is
  one of `under`).
- **A subject word is one token with a hyphen.** Strat2Task's `scheduled tasks` is `scheduled-tasks`; the goal carries it as it was
  handed in, so a plan folds the hyphen itself.
- **Still no version of a record.** Items rest on the folder's hash, so nothing says which record version an effect came from; a changed
  statement is found only because the goal made from it differs.
- **An effect with a measure whose `kind` is null** (revision 3 allows it) is treated as having no measure of effectiveness: the goal
  carries none and `GAP-no-measure` says so.
- **A LEARN item has no key for who it is for** except the `shown` row `For`, a label for a reader, so that is what is read.

## Phase: following revision 4

The vendored spine, its registry file and `docs/contract-17.md` are HUB's at revision 4, byte for byte (the seven spine files; every import is
relative, so no import path had to change); `describe --json` says `part17_revision: 4`. The suite is 543 tests, none skipped, HUB and
Strat2Task beside; `goalslib/lint.py` is unchanged and no existing test was loosened.

The seam the PLANS module found. PLANS turns a goal into steps by matching the goal's `concerns` against library catalogues, but a goal copied
only what its EFFECT concerns, so what the TASKS under the effect concern never reached it (in the shipped example the task T-02, which
concerns `clear:T1053.005`, never became a step). Now:

- **A goal's `concerns` is the sorted union of what its effect concerns and what every task under the effect concerns.** A task is under an
  effect when the effect is in its `under` or is its `group`. Only a task in state `current` is relied on; a `proposed` task's concerns are
  not, and the assumption `ASM-task-proposed` names it; a `retired` task's are left out (no assumption: nothing is waiting). Cycle 1 of the
  shipped example: `GOAL-LOE-0001-E-01` had `hunt:T1053.005, scheduled-tasks` and now has `clear:T1053.005, hunt:T1053.005,
  scheduled-tasks`; `GOAL-LOE-0002-E-02` had and has `harden:M1018, hunt:T1003.001` (its tasks concern only the same entries).
- **The goal rests on its tasks.** `rests_on` gains a row `{input: the Strat2Task document's hash, id: T-nn}` for each task relied on, beside the
  effect and the objectives, and `Rests on` (shown) says `E-01, O-01; tasks T-01, T-02`. GOALS does not copy a role or a task's words: a later
  module that is handed the Strat2Task document too reads each task's own `concerns` and `Role` there (`docs/phase-document.md` says: to know
  which role does a step, hand PLANS the Strat2Task document as well). `detail` and `shown` carry nothing for it: a `shown` row would break the
  four-column limit, and `detail` is never used.
- **What moves a goal.** A task that concerns something new, or a task retired or newly confirmed, changes the goal (its hash, through
  `rests_on`, or its `concerns`). The cause is the task (`upstream-item`, the task's ID, a retired one allowed by C14) where the effect's words and
  measure read as they did, else the effect. Cycle 2 of the example (T-05 retired; its concern `scheduled-tasks` is also the effect's) now
  changes `GOAL-LOE-0001-E-01` (cause T-05, its concerns the same, one row fewer in `rests_on`); the old test "changes no goal" said the
  opposite and was replaced with the new reading. An old `rests_on` row of a task the chain now holds in another state is not carried over.
- **Tolerating Strat2Task's `member`.** Strat2Task's `rests_on` rows may carry `member`; nothing here reads its `rests_on`, so nothing changed.
  The upstream fixtures are Strat2Task's examples as that repository's working tree has them (only `member` rows differ from the earlier copy).
- **`member` on our rows.** A line or authority record inside a folder is rested on by `{input: the folder's hash, id, member: the record's
  hash}` (D8); one handed in by itself, or also by itself, has no `member`. A test changes one record and sees only that member move.
- **LEARN's `for`.** An item is addressed to this module by its key `for`; the shown label `For` is read only for a document in which no item
  has the key (one that predates revision 4). A label saying `goals` on an item whose `for` says another module is not read.
- **Concern entries** are one token each: `<token>:<id>`, split at the first colon (an ID may hold colons), or a word of letters, digits and
  hyphens (the contract's `CONCERN_REF` and `CONCERN_WORD`); an underscore, a dot or a space makes an entry unusable, left out, counted in
  `ASM-concerns-dropped` (for tasks as for effects).
- **A measure whose `kind` is null is no measure for a goal** (it was folded into `GAP-no-measure`): the goal carries none, never read as `moe`,
  and a distinct gap `GAP-measure-kind` says the measure does not say whether it measures performance or effectiveness and what would close
  it (state the kind in Strat2Task). An effect with no measure at all is still `GAP-no-measure`.
- **Tables.** A goal has four `shown` rows (Period, Rests on, Decides, Success) and a line one, so no table passes four `shown` columns and
  nothing goes on the line under it; `Concerns` is the field's own column. The counts a reader wants are in the headline (`2 goals on 2 lines
  for the period`); the line items carry no count, as a count in a line's words or `shown` would move the line whenever a goal came or went.
- **Examples** regenerated by running the library (byte-compared): 65, 63 and 96 lines (63 before for cycle 1; the second document gains the
  one change row). Every one passes HUB's independent checker alone and with its inputs, `--registry` the vendored file, and the whole kit.

Still awkward: a goal's `concerns` no longer says which task each entry came from (read the tasks' own `concerns` in the Strat2Task document,
named by the `rests_on` rows); an effect with no task under it concerns only what it says itself; and a task is under an effect only through
`under` or `group` (a task that sits under an objective with no effect has no goal to carry its concerns).

## Phase: following revision 5

The vendored spine (the seven files), its registry file and `docs/contract-17.md` are HUB's at revision 5, patch 1, byte for byte (every import is
relative, so no import path changed); `describe --json` says `part17_revision: 5`, `part17_patch: 1` and `phase.kinds` as `[{kind, acts}]` for `goal`, `line`
and `authority`, all `acts: false`, equal to the registry's. `goalslib/lint.py` is unchanged and no existing test was loosened; five assertions that
said what revision 4 read (a lesson's cause `upstream-item`, its `read` effect, a lesson naming no goal being a gap, two gaps with one wording)
were changed to say what revision 5 reads, each as strict as before.

- **A lesson reaches this module (E1; the loop's misfit 9).** Every item of a handed-in document of another module whose `for` is `goals` is read, whatever
  its state there; GOALS no longer reads only LEARN's. One lesson is one `read` row (`proposed`, `applied`, `rejected`, `nothing-to-change`) and its
  own `proposed` row with the cause `{kind: lesson, input, id}`, listed under "Needs a person". A lesson that names goals (a `GOAL-` ID, or a chain
  ID that is a goal's effect) is a change to each goal it names: `retired` where it says `retire`, else `changed`. A lesson that names no goal is a
  NEW item to take or leave: GOALS holds nothing else a lesson could be about, so the proposed item is a `line` (`LOE-` and the next number) with the
  lesson's words and no record behind it; accepting it applies nothing (a person writes the line record), and a reject retires it. This is a judgement
  call of this adoption; the kit's lesson for an unnamed thing is the case. Where the goal a lesson names is retired already, or its period is as
  the lesson says, nothing is proposed and the lesson is `nothing-to-change`.
- **What an accept applies.** Retire a goal; move a goal's period where the lesson says `period: <words>` (also `period to`, `period of`, up to 60
  characters, to the next full stop or semicolon). The period moves only where nothing else gives it: a line record's own `period`, or `--period`,
  would put it back the next run, so there the row stays and says `accepted, and this module does not know how to apply it: a person edits the input`.
  A move needs the chain and the line to be handed in again (the goal is made again for the new period); without them nothing can be remade. The
  `changes` row's cause is the decision; the lesson is the one cause in `also`. Everything is idempotent: handed in again, the same accept
  proposes and changes nothing (`nothing-to-change`).
- **Only a person counts.** A `model:` or `persona:` decision about a lesson is `read` `counts-for-nothing` and an `unused` row (`fault: false`);
  the row stays and the lesson is still `proposed`. A decision whose hash is not the lesson item's is `stale`. A decision on GOALS's own row (the
  older way, `about.library` `goals`) works as before. A LEARN document that holds nothing for goals is ONE `read` row, `none-for-this-module`,
  its `id` the document's name (this is what failed HUB's loop test: goals-2 and goals-3).
- **Folders (E4, 5.1).** The spine reads every file under a folder (depth 4, at most 1000); a record deep in a folder is read and rested on by
  `{input: the folder's hash, id, member: the record's file hash}`; an `unused` row names a record inside a folder by its relative path. A
  Strat2Task strategy folder is not an input of GOALS (its chain is the phase document), but one handed in is a `built_from` row of kind `folder`,
  no fault and no `unused` row.
- **Catalogue, help, forms (E8, E9).** A catalogue handed in as a path is an input (it already was: `--catalogue FILE` is the older spelling and gives
  the same bytes); `goals phase --help` prints usage and exits 0 and writes nothing. `goals outcome new DOCUMENT ITEM` and `goals issue new
  [DOCUMENT [ITEM]]` fill the item, its hash, the document and the ready `id` (`out-`/`iss-` and 8 hex digits, the spine's `records.form`) and say first
  that no outcome is written against a goal, line or authority (`acts: false`). The older `outcome new LIBRARY ITEM` stays.
- **Gaps with the same wording are one gap (E5).** Two or more objectives under no goal are `GAP-under-no-goal` with `items`; two or more lines with
  no goal are `GAP-line-no-goal` with `items`; one of either keeps its old ID and sentence. `unused` rows that say the same are still one row each
  (not asked).
- **The loop.** HUB's loop walk (`tests/loop/run_loop.py`, read only) was run into a folder of ours with a private copy of the runner (its form
  fill expected the old outcome form and PLANS's now fills the `id`; nothing in HUB changed): GOALS documents 1, 2 and 3 pass HUB's independent
  checker alone and with the inputs the loop test hands them, `--registry` HUB's file, 0 problems and 0 notes. Goals-2 and goals-3 carry the ONE
  `none-for-this-module` row. The walk's second round (the replay) stopped in the runner at LEARN's proposal, which is not GOALS's.
- **Examples** regenerated by running the library (byte-compared): 64, 63 and 95 lines; the lesson of cycle 2 is a `proposed` row with the cause
  `lesson` and one `read` row `proposed`. Every one passes HUB's independent checker alone and with its inputs, and the whole kit, with the
  rules `a-lesson-for-this-module-is-proposed-and-a-persons-accept-applies-it`, `a-models-decision-about-a-lesson-counts-for-nothing`,
  `phase-help-works` and `a-catalogue-is-an-input`. A length is only ever reported.

Still awkward: a lesson that names no goal becomes a proposed `line` with nothing behind it; the period a lesson names is read from its words (`period:
...`), as GOALS has no structure to read it from; and the Strat2Task examples GOALS holds as its upstream are those of Strat2Task's last commit (its
working tree was being regenerated for revision 5 while this was made, so the test that holds the copy equal to the sibling's examples reports
the difference until GOALS copies the new ones).


## Phase: following revision 5, patch 2

The vendored spine (seven files), its registry file and `docs/contract-17.md` are HUB's at revision 5, patch 2, byte for byte (no import path changed);
`describe --json` says `part17_revision: 5`, `part17_patch: 2`. `goalslib/lint.py` is unchanged and no test was loosened.

- **Why it failed.** Strat2Task, PLANS and LEARN now write 5.2 documents, and the older spine computed another hash for them, so GOALS's cycle-2 and
  cycle-3 documents in HUB's loop test said `the input S2T_... has no row in built_from`.
- **H1.** An item of a handed-in document with `for` = `goals` is GOALS's own `proposed` row only with `asks: "change"`. With `asks: "attention"`
  or no `asks` it is one `read` row (`effect: noted`, `from`, `text`) and nothing else; one `ASM-asks` assumption says so when any had no `asks`. A
  decision about such an item is `nothing-to-change`. The `none-for-this-module` row for a LEARN document with nothing for goals stays. The test fixtures
  that make lessons now mark them `asks: change` (they test the change path); two assertions about a document before revision 4 (shown label `For`, no
  `asks`) say the item is noted and nothing is proposed; one new test covers `attention` and no `asks`.
- **Examples.** Strat2Task's cycle-2 example was copied again (cycle 1 is unchanged); GOALS's examples were made again by the make script and
  byte-compared (64, 63 and 95 lines). Every document passes HUB's independent checker alone and with its inputs, and the whole kit, including
  `an-item-for-attention-is-not-a-decision`.
- **The loop.** HUB's walk (read only) into a folder of ours: GOALS documents 1, 2 and 3 pass `hublib.lint` with the inputs the loop test hands them,
  `--registry` HUB's file, 0 problems and 0 notes. A length or a screen count is only reported.

## Phase: following revision 6 (version 0.2.0)

The vendored spine (seven files), its registry file and `docs/contract-17.md` are HUB's at revision 6, patch 0, byte for byte; `docs/revision-6.md` is copied too.
`describe --json` says `part17_revision: 6`, `part17_patch: 0`, `phase.decisions: "delegable"`.

- **Counts.** `goalslib/phase.py` asks `records.counts(decision, about_item, inputs)` for every decision it reads (about a goal, a line, an authority, or a lesson) and
  decides nothing itself. A decision that counts under an entry is applied as a person's; its `changes` row has the lesson and `{record, list hash, entry}` in `also`, its
  `read` row `under`. One that does not is `counts-for-nothing` with the rule's reason in `unused`; with no list among the inputs the older words are kept, so a document
  made with no list is byte-identical to what 0.1.0 wrote (only `version`, and the hashes that follow from it, differ in the shipped examples).
- **Same item.** The item a row concerns is the item it changes; for a new line a lesson proposes, the item the lesson names as `goals:<ID>` in `concerns`. Rows about one item
  are named `Also about this item` beside it and are ONE gap (`GAP-same-item-<ID>`, one gap for each item); an earlier document's such rows are recomputed, never carried.
- **Beside HUB.** The tests beside HUB were weaker than the siblings': the spine-equality and kit tests skipped silently when HUB reported another revision. They now skip only when HUB is
  not beside, and one test fails if HUB's revision differs from the one vendored. The kit runs all six revision 6 rules against GOALS; none is `not run`.
- **`goals-authority/1` and `hub-actions/1`** are not merged: the first says who holds a role, the second what a role may decide at a level.

## Phase: following revision 6, patch 1 (version 0.2.1)

Spine, registry and contract are HUB's at 6.1 byte for byte; `describe` says `part17_patch: 1`. P1: `records.counts` is handed the kinds of the existing items the lesson names in
`concerns` as `goals:<ID>` (else the item of its row). P3/P4: `Also about this item` rows are `{label, id, text}`, made afresh, the gap only while one waits. P5: the reason of
`counts` is the `unused` wording always; the older words are gone. P6 and P7 were already so (a decision not whole is `unused` with `fault: true` and has no `read` row; a decision
whose lesson is not handed in is another module's). A document made with no list and no decision is unchanged except `version` and the hashes that follow it.

## Phase: the rank of a line (version 0.3.0)

A `goals-line/1` record may state `rank` (HUB's `docs/orient.md`: the hub reads it as the priority of a finding). `phase` lays it beside the line's item as a `beside` row `Rank` with the text
`<n>, where 1 is the most important`: a bare digit as the text made the spine's 17.8 check (every `beside` string is skipped everywhere in the text) blank that digit inside `made_at`, so both checkers
refused the document; the longer text is the designer's ruling, and HUB reads the whole number the text starts with. A bad rank is read as none (assumption `ASM-rank-<ID>`, and a `RANK` problem in `goals check`).
`beside` is outside the hash, so a changed rank is the replaced row citing the record, not a `changes` row. A rank-less document is byte-identical to the one made before (the three shipped cycles are unchanged; a new
`ranked/` example holds the only rank).

## Following revision 6 patch 2 (Q1, Q2), version 0.3.1

The spine (`phasedoc.py`), `contract-17.md` and `revision-6.md` are HUB's at patch 2; `describe` says `part17_patch: 2`. Q1 (the document's own `made_at` is kept whole when strings are set aside) needs nothing of this module.
**Q2.** The same-item gap reads `these concern <ID> and may not all be wanted`, closing `decide which of them is wanted; deciding one does not decide the other`; `<ID>` is the item the rows concern (always an item of
the document here). Rows about more than one item give one gap each, `GAP-same-item-<ID>`, with its own row IDs in `items` (before: one `GAP-same-item`). The shipped Strat2Task documents are Strat2Task 0.2.2's
(commit 50c5dca) again; the three cycles and the ranked example hold no same-item gap, so they changed only in the version (`0.3.1`), the upstream documents they are built from, and the hashes that cover them.

## What is pinned to the hub

The spine code is held byte-equal to HUB's; `registry.toml` is a consistent part of HUB's (every entry it holds equals HUB's, HUB may hold more); `contract-17.md` equals HUB's while both report the same `part17_revision` and `part17_patch`.
No other HUB document is copied: see HUB's `docs/adopting.md`, section 10 "What a library pins, and what it does not".
