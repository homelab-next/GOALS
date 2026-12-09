# GOALS

GOALS: Guidance, Objectives, Authorities, Lines, Strategy.

**GOALS takes no action.** It keeps records and prints. An authority record says who MAY decide, at which gate, over which
scope and until when; it never lowers a library's gate, and GOALS never resolves two authorities that disagree: it reports both.
`approved-stated` is a claim written in a file by someone who typed a name: it is not an authenticated decision and nothing is
done because of it.

**Status: usable for exercises only. It has not been reviewed by a person.** Stages A and B of the design (`docs/design.md`) are
built: the five records (document, objective, line of effort, authority, decision), `add` from TOML files read as hostile input,
`approve` and `reject` as stated claims, the state derived on every read, the gaps in their exact wording, the
authorities export (`goals-authorities/1`; the export toward Strat2Task is retired, see below), the `phase` verb, reference checks against catalogue snapshots, the private overlay and
the read-only MCP server (600 calls a minute at most), and the independent checker (`goalslib/lint.py`, written from the
design alone, importing nothing of the library): every write is checked before it is kept, and `goals check` runs it over a
data folder. Not built: authenticated decisions (the host's work, so `approved` and `rejected` do not exist yet), the
importer for Word, PowerPoint and PDF (that
is Strat2Task's), chain building or link suggestion (also Strat2Task's), the scheduled review agent, a web interface. Real content
lives in your own data folder, never in this repository, which ships invented examples.

GOALS is the content library for strategy and guidance in the family: the documents that set direction, the objectives an
organisation commits to with their measures, the lines of effort that group them, and the roles that may decide or approve.
No network contact, no credentials, no change to any system. Python 3.11 or later, standard library only. Package `goalslib`,
command `goals`, token `goals`.

## Use

Every command takes `--json` (print the `library-answer/1` document), `--data DIR` (a data folder of stored records; without it
the invented examples shipped in `goalslib/data/examples` are read and a writing command is a dry run) and `--context DIR`.

```sh
goals describe --json
goals list
goals list --state approved-stated --kind document --json
goals list --query detection
goals get DOC-0001
goals get DOC-0002 --as-of 2026-06-01
goals get OBJ-0001 --section measures --json
goals get DEC-0002   # outweighed by the later decision DEC-0003, still served
goals gaps --as-of 2026-06-01
goals catalogue --json
goals template objective
goals add objective goalslib/data/inputs/obj-1.toml --date 2026-01-02   # a dry run: nothing is written without --data
goals add authority goalslib/data/inputs/aut-3.toml --catalogue goalslib/data/catalogues/hunt-example.json --date 2026-01-02 --json
goals approve OBJ-0002 --by "Reviewer Two" --date 2026-03-12   # a dry run
goals reject OBJ-0002 --by "Reviewer Two" --date 2026-03-12 --reason "Too broad." --json
goals reject OBJ-0002 --by "Reviewer Two" --date 2026-03-12   # exit 1: a reject needs a reason
goals export --for strat2task   # exit 2: the export toward Strat2Task is retired; see goals phase
goals check --as-of 2026-06-01   # the independent checker over the data folder: exit 0 clean, 3 notes, 1 a problem
goals authorities --for clear --as-of 2026-06-01
goals authorities --as-of 2026-06-01 --json
goals get DOC-9999   # exit 2: an unknown ID, with the nearest valid IDs
goals scenarios
goals phase   # nothing handed in: exit 0, and the document says what it needs
goals phase goalslib/data/phase-examples/upstream/S2T_20261210T090000Z.md goalslib/data/phase-examples/inputs/lines goalslib/data/phase-examples/inputs/authorities --case C-EXAMPLE --made-at 2026-12-12T09:00:00Z --period "the first quarter of 2027"
goals phase goalslib/data/phase-examples/upstream/S2T_20261210T090000Z.md goalslib/data/phase-examples/inputs/lines goalslib/data/phase-examples/inputs/authorities --made-at 2026-12-12T09:00:00Z --json
goals phase goalslib/data/phase-examples/upstream/S2T_20261210T090000Z.md goalslib/data/phase-examples/inputs/owner --made-at 2026-12-11T09:00:00Z
goals outcome new goalslib/data/phase-examples/documents/GOALS_20261212T090000Z.md GOAL-LOE-0001-E-01
goals issue new --phase goals
```

Exit codes: 0 done; 3 served but incomplete (a damaged or odd data folder, a stale decision or reference, a cut, an unreadable
file); 1 refused (a reject with no reason, a decision on a replaced record, a name the private folder does not allow, two files of
one ID); 2 input not known or unreadable (an unknown ID, a data folder that cannot be read, a command line that cannot be read).
A gap is never an error: `gaps` exits 0. `goals check` exits 0 clean, 3 with only notes, 1 with a hard problem (the problems are
in the answer's error), 2 when the folder cannot be read. A write the checker refuses (a parent-objective cycle, a record that
replaces itself, a `valid_from` after `valid_until`, ...) exits 1 with its reasons and stores nothing. A traceback never reaches standard output.

## Phase: the goals for a period

GOALS is a PHASE MODULE of the family (part 17 of the family contract, `docs/contract-17.md`, held in the HUB repository and copied
here): a function handed documents that hands back ONE Markdown document for a person or an agent to act on. It is SECOND in the
owner's main loop. Strat2Task turns guidance into a chain (strategy, objectives, effects, tasks); `goals phase` takes that
document, the owner's lines of effort and operation and a period, and hands back the goals for the period: what is to be true by
when, along which lines, and who may decide what. PLANS reads that document next. Handed its own earlier document and
almost nothing else, it changes almost nothing and says so.

    goals phase [INPUT ...] [--case ID] [--made-at TIME] [--out DIR] [--context DIR] [--period TEXT] [--json]   (--catalogue FILE, repeatable, still works)

The inputs, in any order: Strat2Task's phase document (the chain); the owner's lines in GOALS's record schema (`goals-line/1`, a
folder of them, with the optional keys `rank` (a whole number of 1 or more, 1 the most important: a `Rank` row beside the line's item, nothing else), `takes_in`, the IDs of the objectives or effects of the chain the line takes in, and
`period`); `goals-authority/1` records; the owner's own text, whose lines become lines of effort only through a proposal a
person took; its own earlier document; LEARN's document (every item addressed to `goals` becomes a proposed row of its own, applied only by a person's accept; a document with nothing for `goals` is one `read` row); decisions; catalogue snapshots, handed in like any input (`--catalogue FILE` is the older spelling); an
outcome's recorded value for a goal's measure and an EVAL ledger row (each shown `beside` the goal that carries the measure: it
edits no goal and changes no hash). The document holds three kinds of item: `goal` (one for each effect a line takes in;
an objective a line names stands for its effects), `line` (with its goals directly under it) and `authority` (reference content,
who may decide what, by role). A goal reads "By the end of <period>: <the effect's own statement>", carries the effect's own
measure of effectiveness with its target, the period, what it rests on and who decides, or `no authority covers it`; and as
fields `concerns` (the sorted union of what the effect concerns and what each `current` task under it concerns, so PLANS can match it to library items; the goal rests on those tasks, and the role of each is in the Strat2Task document, which PLANS is handed as well), `under` and `group`
(its line). It reads Strat2Task's keys `under`, `concerns` and `state` (an item `proposed` is not relied on and an assumption says
so; one `retired` gives a proposed retirement for a person to decide), never its `detail`. `--period` is an argument: it is in the
document's `arguments` and is the cause of a change only it made. Part 17 revision 6, patch 0 (`describe` says so, and `phase.kinds` says that no outcome is written against a goal, a line or an authority). Its ID is `GOAL-` and the IDs of its line and of its effect, so it is the
same goal while both are. Nothing is invented: what the chain does not hold is a gap, never a goal; no target is ever made up.
`docs/phase-document.md` is the hand-off for PLANS (every item kind, ID shape and key, with an excerpt of the data),
`docs/phase-spec.md` is the specification, `docs/notes.md` ("Phase: points settled while building") says what the contract left
open, and `goalslib/data/phase-examples` holds the examples, made by running the library (`tests/make_phase_examples.py`).

Exit codes of `phase`: 0 a document was made, whatever it lists as assumed or as a gap; 3 a document was made and an input could
not be used (unreadable, cut, a hand-edited data block or text); 1 the file to write exists; 2 a bad argument or a path that does
not exist. `--out DIR` needs `--made-at` and writes `GOALS_<time>.md`, never over a file. `goals phase --help` prints usage and exits 0. `goals outcome new DOCUMENT ITEM` and `goals issue new [DOCUMENT [ITEM]]`
print the blank forms (`phase-outcome/1`, `phase-issue/1`) with the item, the document and the `id` filled in. The read-only MCP server has a sixth tool, `goals_phase`.

**The export toward Strat2Task is retired (2026-12-08).** GOALS reads Strat2Task now: `goals export --for strat2task` and
`goals-context/1` are gone, and `phase` replaces them. The record commands and `goals authorities` stay.

## The records

A data folder holds one JSON file for each record, written once and never edited by the library: `documents/DOC-NNNN.json` (and
its Markdown body `DOC-NNNN-body.md`), `objectives/OBJ-NNNN.json`, `lines/LOE-NNNN.json`, `authorities/AUT-NNNN.json`,
`decisions/DEC-NNNN.json`. A change is a NEW record that names the old one in `replaces`. IDs are the highest number plus one; a
gap is kept. Nothing computed is stored: state, flags, trust and a decision's standing are derived on every read.

| State | What makes it |
|---|---|
| `draft` | no decision counts |
| `approved-stated`, `rejected-stated` | the winning decision (the non-stale one with the later date, then the higher number) bound to the record's current hash says so |
| `superseded` | another record of the kind names it in `replaces`; a decision on it counts for nothing |

Beside the state, with `--as-of D`: `review-due` (a document's `review_date` before D), `lapsed` (an authority's `valid_until`
before D), `not-yet-valid` (its `valid_from` after D). Without `--as-of` none is checked and the answer says so. A decision
written against another version of its record is stale and counts for nothing. Trust words are `skeleton`, `drafted`, `reviewed`,
`tested`; nothing a file says can make a record more than `drafted`.

## Add

`goals add document|objective|line|authority FILE... --date D --data DIR` reads TOML (or JSON) files a person filled from
`goals template KIND` as hostile input. Only an unreadable file is turned away (not TOML or JSON, not a table, a `schema` that is
not the kind's, too large, a link, not there); every other fault is a gap note or a default stored on the record (`gap_notes`,
`defaults`). An authority names a ROLE, never a person. A document's `body_file` is a plain file name beside the TOML file: it is
read as hostile text (at most 100,000 bytes, then cut and said), cleaned of control characters and stored beside the record with
its hash. The same content is not stored twice. At most 100 files, 50 measures, 50 objectives to a line and 50 decision entries
are read; every cut is counted (exit 3). A reference `<token>:<id>` in a scope is checked against `--catalogue` snapshots
(`library-catalogue/1` files, read as hostile data): one exact match is `references_checked`, none or several is a gap, no snapshot
is a `defaults` row.

## Decisions, gaps and the authorities export

`goals approve ID --by NAME --date D` and `goals reject ID --by NAME --date D --reason TEXT` write a `goals-decision/1` bound to
ONE record's hash. A typed name proves nothing, so every output says it is a claim written in a file. `goals gaps [--as-of D]`
states every gap in the design's words: an objective with no parent document or no measure, a document with no objective, a line
that names a missing objective, an authority with no issuing document, a level with no records, two authorities that cover one
(library, gate, scope) with different roles, a lapsed authority, a record past its review date. `goals authorities [--for TOKEN]` prints
`goals-authorities/1`, with lapsed, not-yet-valid, unapproved and replaced authorities listed apart and never as valid. It only
prints: a person or the host places the file. It is the `data` of the answer; `--document` prints the document alone.

## Check

`goals check [--data DIR] [--catalogue FILE]... [--as-of D]` runs the independent checker (`python3 -m goalslib.lint --data DIR`
is the same checker on its own). A reference to a record that is not stored is a gap, never a problem; a hash that does not
recompute, a stored `state`, a decision naming a missing record, a cycle, a body file changed after it was stored and a gate word
other than `approve` or `two-person` are problems. The shipped examples check clean.

Text from a record is read as one printable line (a tab is a space), at most 1000 characters, before it is shown; a cut is noted.
It then goes through the danger screen (`goalslib/danger.py`): a text that plainly is a trap, or imitates the placeholder
`[withheld: ...]`, is shown as `[withheld: <class>]` and the note names the field. See `docs/context.md` for the private overlay
(`goals/roles.toml`: which person holds which role, which can only refuse a name) and `docs/testing.md` for the suite.

## Documents

`docs/design.md` is the design, `docs/decisions.md` the decisions it rests on, `docs/outline.md` the first outline,
`docs/contract.md` the family's shared contract (copied unchanged), `docs/contract-17.md` the phase-document contract (HUB's, copied
unchanged), `docs/phase-spec.md` what `phase` does, `docs/notes.md` the points the design left open and how they
were settled in the build, `docs/context.md` the private overlay, `docs/testing.md` the tests.

Tests: `python3 -m unittest discover -t . -s tests`.

Licence: Apache-2.0.
