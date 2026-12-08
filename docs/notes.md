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

1. **Which JSON a decision's hash binds to.** G12 says "the target record's canonical JSON"; G06-G09 say `content_hash` is
   the hash of "its fields". Read: a decision matches when its `target_sha256` equals the hash of the defined keys with
   `content_hash`, of every key, or `content_hash` itself. A mismatch with all three is stale (a note).
2. **What `content_hash` covers.** Read: every key the schema defines but `content_hash`, optional ones when present
   (`defaults`, `gap_notes`, the reference fields); an unknown key changes nothing and is a note. A mismatch is a problem
   (G06-G09 say so plainly).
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
8. **A reference to nothing.** A `parent_document`, `parent_objective` or `issued_by` that names no stored record is a
   problem (REF), as is a `parent_objective` cycle: the design calls these ids of stored records. A missing id in a line is
   the exception of point 7.
9. **Which records the gaps count.** "A level with nothing in it": any stored document or objective counts, in any state, and
   only the three known levels are expected; `other` is not. "A document with no objective": any stored objective naming it as
   parent counts. A superseded authority is outside the conflict check.
10. **Gaps with an as-of.** decisions.md lists seven gaps; design section 6 adds lapsed and review-due. `derive_gaps` lists
    those two only with an as-of. `not-yet-valid` has no wording and is a flag only.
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
