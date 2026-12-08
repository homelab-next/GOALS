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

Where contract 17 (revision 2) or `docs/phase-spec.md` was silent, awkward or in conflict with a rule that was already here. In the
order met. The points marked **designer** are for whoever owns the contract or Strat2Task.

- **A period has no home in GOALS's schema.** `goals-line/1` has `name`, `objectives`, `end_state`, `replaces`; nothing holds a
  period, and the spec's "the period, in GOALS's record schema" has no record to be in. Settled: the optional key `period` of a
  line record (the owner's words), and `--period TEXT`, the period for a line that has none. A period that moves must have a cause
  among the inputs (17.5): a line record that now says it is one (`record`); `--period` alone is not an input, so a period changed
  only there is NOT applied: the goal keeps its earlier period and a gap for a person (`GAP-period-kept`) says to write it in the
  record. A period cannot be taken from the owner's text either: a proposal's `becomes.kind` must be an item kind of the module,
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
- **A suggested record is not relied on.** Strat2Task's `Status` (confirmed or suggested) is only a `shown` row, not the item's state.
  An effect that is `suggested` gives no goal and is a gap on the line; a `proposed` or `retired` chain item likewise.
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
- **Gaps printed twice (designer).** Revision 2 prints a gap for a person in section 2 and again in section 5. HUB's working tree already
  asks (revision 3) that it be printed once: its checker finds a problem in every document this spine renders that has a gap for a
  person. The vendored spine is revision 2 as asked, so the tests that hold this library against HUB run only where HUB follows revision 2
  (`GOALS_HUB` names a checkout of the commit the spine was copied from); against that checkout the kit passes every rule and the
  checker finds nothing.
- **HUB's registry needs the kind `goal`.** The records `goals-line/1` and `goals-authority/1` and the kinds `line` (`LOE-[0-9]{4,}`)
  and `authority` (`AUT-[0-9]{4,}`) are listed already. To add under `goals`: kind `goal`, shape `GOAL-LOE-[0-9]{4,}-[OE]-[0-9]{2,}`.
  Until then the checker notes it and does not fail. `describe --json` `phase.id_shape` is the source.
- **The MCP server's `clean` takes line feeds out of a text**, which would flatten the document; the `goals_phase` text is cleaned line
  by line. A phase document is an object: a record is written to a temporary file, read as a file would be, and the folder removed.
- **An EVAL ledger and an outcome** edit no goal and are not shown beside one: the ledger is `unused` (not a fault), the row saying how
  many of the goals' items or measures it names; an outcome is `unused` (it goes to EVAL).
- **Existing tests touched, each with a reason.** `test_export.py` (the export tests are removed with the command; one test says the
  command is gone); `test_rulings` k7, k9, r18, `test_danger`, `test_cli_read`, `test_intake`, `test_fuzz`, `support.py` (the export is no
  longer one of the commands they drive); `test_bounds` (its one export bound is removed with the command); `test_mcp` and
  `test_cli_read` (six tools, not five); `test_docs` (HUB's contract text, copied unchanged, names a drive path as an example of what must
  not appear); `contract_shapes.json` (the retired export answer and the `goals-context/1` schema leave; nothing else is lost).
- **Two screens.** A complete first cycle of two goals takes 48 lines of sections 1 to 5; ten goals on five lines with two authorities take
  73 (a table row wraps to two or three lines). A test holds that ten goals fit two screens.
- **The examples** (`goalslib/data/phase-examples`, made by `tests/make_phase_examples.py`): cycle 1 (Strat2Task's own cycle-1 document,
  two lines, two authorities, a period): 61 lines, 2 goals, 6 items, no gap. The degraded one (the chain and the owner's lines as plain
  text, one proposal taken and one not): 69 lines, no goal, 3 gaps and a proposal waiting. Cycle 2 (its own document, Strat2Task's
  cycle-2 document with a task retired, a LEARN-shaped document with one lesson for goals, one decision): 90 lines. Carried forward in
  cycle 2: 5 of the 6 items keep their `sha256` and state (the sixth, a goal, is retired by the decision, the one change); the task
  retired upstream changes no goal; one lesson waits as a proposal; 20 of the 36 non-blank lines of the first document's text appear
  again, the rest being the new gap (the lines and authorities were not handed in again), the change, the proposal and the
  first-document name.
