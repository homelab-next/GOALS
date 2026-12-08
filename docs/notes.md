# GOALS: notes from the build

## Design points settled while building

Where `docs/design.md` is silent, contradicts itself or cannot be built as written, the cautious reading was built. Each point
is listed here; the design is not edited. `docs/decisions.md` overrides the design, and the family rulings of LEARN (R1 to R21) are
applied where the same question arises (second table below).

1. **The winner rule (5.1).** The row "every stored decision has a winning decision of reject" is read as: the winning decision
   decides. The non-stale decision with the later date (then the higher DEC number) wins; an `approve` winner gives
   `approved-stated`, a `reject` winner `rejected-stated`; no non-stale decision gives `draft`.
2. **Two hashes.** `content_hash` (1.1 to 1.4, G06 to G09) is over the content a person gave, as read: document `level, title,
   issuer, issued, review_date, body_sha256, replaces`; objective `statement, level, parent_document, parent_objective, measures,
   replaces`; line `name, objectives, end_state, replaces`; authority `role, decisions, issued_by, valid_from, valid_until,
   delegable, replaces`. Not the ID, the date written, the notes or the check against a snapshot, so the same content twice is found
   as a duplicate. A decision's `target_sha256` (1.5, G12) is the hash of the whole record over the keys its schema defines (R1),
   so a key added by hand changes no hash and no state, and a changed record makes its decisions stale. A `content_hash` that does
   not recompute is a note on read (exit 3).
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
   as-of <date>)`; `valid_until is before valid_from`; `library token not in the known list, kept as written`; `name not stated`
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
12. **`goals-authorities/1`.** Added lists `not_yet_valid` and `superseded`, and per entry `flags`, `label`, `references_checked`,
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
26. **Not built that the design lists.** The independent checker and `tests/oracle.py` (13.1, 13.3: the checker is another author's);
    the MCP rate limit of 600 calls a minute (13.5); the scenario files `expect.toml` (the steps and expectations are one
    `scenario.toml`), and breaks of a stored folder that only a checker could refuse (only the hand edit of `stale-decision` is
    driven). The scenarios do not include `empty-intake`, `over-cap` and `duplicate-id`: they are tests (`test_intake`,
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
