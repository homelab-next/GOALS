# The phase document of GOALS: the hand-off for the next module

For the author of PLANS (and anything else that reads `GOALS_<time>.md`). It says what `goals phase` hands back: every item kind, its ID
shape, and the keys each carries. The contract is `contract-17.md` (revision 3); `phase-spec.md` says what the module does; this says what
you can rely on when you read the data block (the last section of the document, a `phase-document/1`). Read the data, never the text above
it. A decimal or a model's words are never a number here: where a field is absent or null, nothing was said.

## Items

An item is never dropped, only retired. There is no legend item: the document has none to skip.

| Kind | ID shape | What it is | Keys beside the common ones |
|---|---|---|---|
| `line` | `LOE-` and 4 or more digits | a line of effort or operation the owner gave: its name and its end state | `shown` `Period` |
| `goal` | `GOAL-LOE-` 4+ digits `-` `E` or `O` `-` 2+ digits | what is to be true by the end of the period, on one line, for one effect | `group`, `under`, `concerns`, `measure`, `shown`, `beside` |
| `authority` | `AUT-` and 4 or more digits | who may decide what, by role (reference content) | `shown` `Valid` |

The common keys are `id`, `kind`, `text` (one line, `carried: true`), `state`, `rests_on` and `sha256`. `detail` is never used: nothing is a
string convention. The goal's ID holds the ID of its line and the ID of the effect it rests on, so it is the same goal while both are.
The registry (`hublib/data/registry.toml`, entry `goals`) holds the three shapes.

`state` is `current`, `proposed` (a line made from the owner's text by a proposal nobody has taken: it waits under "Needs a person"; do not
rely on it) or `retired` (kept, never returned to). A retired goal's line no longer names its effect, or a person decided so. A goal whose
effect Strat2Task retired stays `current` and a `proposed` row `P-RET-<goal>` asks a person; do not treat it as retired until it is.

## The keys, and what each means

- **`group`** (goals): the ID of the goal's line. **`under`** (goals): `[the line's ID]`; both are in the hash. Lines and authorities have
  neither. A goal rests on its line and on the chain through `rests_on`: rows `{input, id}` for the effect (`E-nn`), each objective it sits
  under (`O-nn`) and the line, `input` being the data hash of the document that holds the item.
- **`concerns`** (goals): the sorted list of what the effect it rests on concerns, copied: `<library>:<id>` (`hunt:T1053.005`, `harden:M1018`)
  or a subject word (a space in Strat2Task's phrase is a hyphen here: `scheduled-tasks`). This is what a plan uses to find the library items
  that could serve the goal; fold the hyphen if you match a word against a record's own. In the hash. Absent where the effect concerns
  nothing. It is checked against a catalogue snapshot only where one was handed in (a gap says what is not in it).
- **`measure`** (goals): the effect's measure of effectiveness, copied: `{id, kind: "moe", indicator, target, target_in_words}`. `target` is a
  whole number, a boolean, `{op, value}` or null; where it is null and `target_in_words` is null, no target was stated and a gap
  `GAP-no-target` says so. Absent where the effect has no measure (a gap `GAP-no-measure`): then nothing can show the goal was reached.
- **`shown`** (printed as columns; for the reader, not the program): a goal has `Period` (the period, or `not given`), `Rests on` (the effect
  and objective IDs), `Decides` (the roles of the authorities that cover the goal, or `no authority covers it`) and `Success` (the indicator
  and its target, only where the effect has a measure). A line has `Period`; an authority `Valid` (its dates and, if past, `lapsed`).
  `Concerns` is not a `shown` label: HUB prints the column from the field.
- **`beside`** (goals; outside the hash, never a change): what a handed-in record says about the measure the goal carries. `Recorded` is a
  value a `phase-outcome/1` recorded for that measure (`<date>: <indicator> = <value>`); `Scored` is a row of an EVAL ledger about the
  measure or the goal (`<score>`). Each row has `text` (carried), `input` (the hash of the record) and `id` (the record's own, or for a
  ledger row its citable ID `<row>#<key>` where it has a key). It is a fact about a recording or a score: it does not say the goal is met and
  it changes no `state`. Carried to every later cycle.

## What `arguments` holds

`arguments` is present only when an argument decided what the document says. For GOALS it is `{"period": "<the words given with
--period>"}`, and only where some item took its period from it: a line record's own `period` comes first, then the argument, then the
period the item already had. Replay needs it. A change that the argument alone made has the cause `{"kind": "argument", "name": "period"}`;
one that a line record's `period` made keeps that record as the cause.

## A small excerpt

A line and a goal of the second invented cycle (`goalslib/data/phase-examples/documents/GOALS_20261218T090000Z.md`), the goal with an outcome
and a ledger row beside it (`rests_on`, `carried` and `sha256` are left out, and the hashes are cut, here; a test holds this excerpt to the
shipped document):

```json
{"id":"LOE-0001","kind":"line","shown":[{"label":"Period","text":"the first quarter of 2027"}],"state":"current","text":"Detect and respond: A persistence mechanism on a workstation is found within a day."}
{"beside":[{"id":"out-weekly-check","input":"5004eab1...","label":"Recorded","text":"2026-12-15: count at the weekly check = 0"},{"id":"ROW-goals-unexplained-scheduled-tasks","input":"07abed97...","label":"Scored","text":"partly"}],"concerns":["hunt:T1053.005","scheduled-tasks"],"group":"LOE-0001","id":"GOAL-LOE-0001-E-01","kind":"goal","measure":{"id":"unexplained-scheduled-tasks","indicator":"count at the weekly check","kind":"moe","target":0,"target_in_words":null},"shown":[{"label":"Period","text":"the first quarter of 2027"},{"label":"Rests on","text":"E-01, O-01"},{"label":"Decides","text":"Head of Incident Response; Security Programme Director"},{"label":"Success","text":"count at the weekly check: 0"}],"state":"current","text":"By the end of the first quarter of 2027: Every new scheduled task on a workstation is known and explained.","under":["LOE-0001"]}
```

## The rest of the document, as it matters to a reader

- **`proposed`**: a line made from the owner's text that nobody took (`item: null`), a goal a lesson suggests changing (`P-<goal>-<lesson>`), a
  goal whose effect Strat2Task retired (`P-RET-<goal>`, cause the upstream item). None is applied. **`for_a_person`** lists them with every gap
  whose `for` is `person`; a gap for a person is shown once, under "Needs a person", and section 5 holds the others.
- **`gaps`**: `GAP-no-chain`, `GAP-no-lines`, `GAP-under-no-goal-<O-nn>` (an objective no goal rests on), `GAP-line-names-<LOE>`,
  `GAP-line-<LOE>` (a line with no goal), `GAP-no-authority`, `GAP-no-cover` (goals no authority covers), `GAP-no-measure`, `GAP-no-target`,
  `GAP-concerns` (an entry a handed-in catalogue does not hold), `GAP-recheck`, `GAP-lines-<file>`, `GAP-kept`, `GAP-input`.
- **`changes`**: exactly the items whose hash or state differ from the earlier document, each with a `cause` (`record`, `argument`,
  `upstream-item`, `decision`, `proposal`, `owner-line`) and, where two inputs caused it, `also`. A proposed item is never in it.
- **`assumptions`**: `ASM-period` (no period was given), `ASM-goal-words`, `ASM-line-kind`, `ASM-authority`, `ASM-upstream-proposed` (the
  Strat2Task items no person confirmed: no goal rests on them) and `ASM-concerns-dropped`.
- **`unused`**: what was understood and set aside (an outcome that records no value of a measure here, an EVAL ledger with no row for one, a
  model's decision) with `fault: false`; what could not be used at all with `fault: true`. The exit code is 3 for those.

What this module does NOT say: whether a goal is met (a `beside` row is a recording, not a verdict), which library item to use, or which task
serves a goal: PLANS reads Strat2Task's tasks (`under` an effect) beside this document and matches by `concerns`.
