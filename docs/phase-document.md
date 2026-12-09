# The phase document of GOALS: the hand-off for the next module

For the author of PLANS (and anything else that reads `GOALS_<time>.md`). It says what `goals phase` hands back: every item kind, its ID
shape, and the keys each carries. The contract is `contract-17.md` (revision 6, patch 1); `phase-spec.md` says what the module does; this says what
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
  under (`O-nn`), **each task under the effect that is `current`** (`T-nn`: the task items of the Strat2Task document, beside the effect and
  objective) and the line, `input` being the data hash of the document that holds the item. Where the line or an authority was handed in
  inside a folder, its row carries `member`, the hash of that one record, and `input` is the folder's hash (D8): a change to that record is
  visible. A retired task has no row; a `proposed` one has none either.
- **`concerns`** (goals): the sorted union of what the effect it rests on concerns AND what every task under that effect concerns (tasks in
  state `current`; a `proposed` task's concerns are not relied on and the assumption `ASM-task-proposed` says so; a `retired` task's are left
  out). Each entry is one token: `<token>:<id>` (`hunt:T1053.005`, `clear:T1053.005`, `harden:M1018`; split at the FIRST colon, an ID may hold
  colons) or a subject word of letters, digits and hyphens (a space in Strat2Task's phrase is a hyphen here: `scheduled-tasks`); anything else
  is left out and `ASM-concerns-dropped` says how many. This is what a plan uses to find the library items that could serve the goal, and it
  now holds what the tasks need, not only the effect: a task that concerns `clear:T1053.005` makes that entry a concern of its goal. Fold the
  hyphen if you match a word against a record's own. In the hash. Absent where nothing concerns anything. It is checked against a catalogue
  snapshot only where one was handed in (a gap says what is not in it).
- **Which role does a step.** GOALS carries no role and no task text: they are Strat2Task's. The goal's `rests_on` names its tasks (`T-nn`,
  `input` the data hash of the Strat2Task document), so a later module that is handed that document too reads each task's own `concerns` and
  its `shown` `Role` there. **To know which role does a step, hand PLANS the Strat2Task document as well** (the one named in this document's
  `built_from`, the newest handed in). Without it PLANS can match a step by `concerns` but cannot say who does it.
- **`measure`** (goals): the effect's measure of effectiveness, copied: `{id, kind: "moe", indicator, target, target_in_words}`. `target` is a
  whole number, a boolean, `{op, value}` or null; where it is null and `target_in_words` is null, no target was stated and a gap
  `GAP-no-target` says so. Absent where the effect has no measure (a gap `GAP-no-measure`): then nothing can show the goal was reached.
  Also absent where the effect's measure has `kind` null: it says neither performance nor effectiveness, so it is no measure for a goal and
  the gap `GAP-measure-kind` says what would close it (state the kind in Strat2Task); it is never read as `moe`.
- **`shown`** (printed as columns; for the reader, not the program): a goal has `Period` (the period, or `not given`), `Rests on` (the effect
  and objective IDs, then `; tasks ` and the IDs of the tasks relied on), `Decides` (the roles of the authorities that cover the goal, or `no authority covers it`) and `Success` (the indicator
  and its target, only where the effect has a measure). A line has `Period`; an authority `Valid` (its dates and, if past, `lapsed`).
  That is four columns, the most a table may have (D11): nothing further is shown. `Concerns` is not a `shown` label: HUB prints the column
  from the field. A goal table reads with the headline, which says the counts (`2 goals on 2 lines for the period`).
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
{"beside":[{"id":"out-weekly-check","input":"9f3ad40a...","label":"Recorded","text":"2026-12-15: count at the weekly check = 0"},{"id":"ROW-goals-unexplained-scheduled-tasks","input":"07abed97...","label":"Scored","text":"partly"}],"concerns":["clear:T1053.005","hunt:T1053.005","scheduled-tasks"],"group":"LOE-0001","id":"GOAL-LOE-0001-E-01","kind":"goal","measure":{"id":"unexplained-scheduled-tasks","indicator":"count at the weekly check","kind":"moe","target":0,"target_in_words":null},"shown":[{"label":"Period","text":"the first quarter of 2027"},{"label":"Rests on","text":"E-01, O-01; tasks T-01, T-02"},{"label":"Decides","text":"Head of Incident Response; Security Programme Director"},{"label":"Success","text":"count at the weekly check: 0"}],"state":"current","text":"By the end of the first quarter of 2027: Every new scheduled task on a workstation is known and explained.","under":["LOE-0001"]}
```

## The rest of the document, as it matters to a reader

- **`proposed`**: a line made from the owner's text that nobody took (`item: null`), a goal a lesson suggests changing (`P-<goal>-<lesson>`, cause
  `{kind: lesson, input: the lesson document's hash, id: the item's ID}`), a new `line` item that holds a lesson naming no goal (`item: null`,
  cause the lesson), a goal whose effect Strat2Task retired (`P-RET-<goal>`, cause the upstream item). None is applied. **`for_a_person`** lists them with every gap
  whose `for` is `person`; a gap for a person is shown once, under "Needs a person", and section 5 holds the others.
- **`gaps`**: `GAP-no-chain`, `GAP-no-lines`, `GAP-under-no-goal-<O-nn>` (an objective no goal rests on; two or more are ONE gap `GAP-under-no-goal` with `items`), `GAP-line-names-<LOE>`,
  `GAP-line-<LOE>` (a line with no goal; two or more are ONE gap `GAP-line-no-goal` with `items`), `GAP-no-authority`, `GAP-no-cover` (goals no authority covers), `GAP-no-measure`, `GAP-measure-kind` (an effect whose measure has no kind), `GAP-no-target`,
  `GAP-concerns` (an entry a handed-in catalogue does not hold), `GAP-recheck`, `GAP-lines-<file>`, `GAP-kept`, `GAP-input`.
- **`changes`**: exactly the items whose hash or state differ from the earlier document, each with a `cause` (`record`, `argument`,
  `upstream-item`, `decision`, `proposal`, `owner-line`) and, where two inputs caused it, `also`. A proposed item is never in it.
- **`assumptions`**: `ASM-period` (no period was given), `ASM-goal-words`, `ASM-line-kind`, `ASM-authority`, `ASM-upstream-proposed` (the
  Strat2Task items no person confirmed: no goal rests on them), `ASM-task-proposed` (the tasks no person confirmed: what they concern is not
  relied on) and `ASM-concerns-dropped`.
- **Lessons** (revision 5, E1; 5.2 H1): only an item with `asks: "change"` becomes GOALS's own `proposed` row, as below. An item `for` goals with
  `asks: "attention"`, or with no `asks`, makes no `proposed` row and no `changes` row: it is ONE `read` row (`kind: lesson`, `effect: noted`, `from` the
  sending library's token, `text` the item's text exactly), which the spine prints under `### For your attention`; when any such item had no `asks` there is
  ONE assumption (`ASM-asks`, `stands_for` "an item that is for this module and does not say what it asks"). A decision about such an item is `nothing-to-change`.
  A document that predates the key `for` has no `asks` either, so its items are read as attention. Every item `for` goals is read, whatever its state there
  (`proposed` or `current`; a `retired` one is withdrawn and proposes nothing); a document that predates the key, with no `for` on any item, is read by
  the shown label `For`. Each is one `read` row (`kind: lesson`, `input` the document's hash, `id` the item's ID) and its own `proposed` row. A
  person's `phase-decision/1` whose `about` names the lesson item (library `learn`, the item's ID and hash) accepts or rejects it here. Accept
  applies what GOALS knows how to apply: retire a goal the lesson names and says to `retire`; move a goal's period where the lesson says `period:
  <words>` (or `period to`, `period of`) and neither the line record nor `--period` gives it. The `changes` row has the decision as its cause and the
  lesson in `also`. Otherwise the row stays and says `accepted, and this module does not know how to apply it: a person edits the input`
  (the decision and the lesson are `nothing-to-change`). Reject removes the row (a line it proposed is retired) and it is not proposed again while
  the lesson is the same. A `model:` or `persona:` decision counts for nothing. A LEARN document with nothing for goals is ONE `read` row,
  `effect: none-for-this-module`, `id` the document's name.
- **Decisions made under delegation** (revision 6). Every decision GOALS reads is asked of the spine's one rule, `records.counts(decision, about_item, inputs)`;
  GOALS never decides whether one counts. `about_item` is `{library: goals, kinds: <the kinds (goal, line, authority) of the EXISTING items the lesson names in `concerns` as `goals:<ID>`, else of the item its row is or changes>, change: <the
  lesson's `Change` word>}`. A person's decision always counts. A model's counts only when the `hub-actions/1` list handed in (issued by a person) holds the entry its `under` names,
  the entry fits (decision word, library, kind, change, role), no restraint stops it, and the level in force (`hub-level/1`) is not below the entry's `from_level` and is the level
  the decision says. Then it is applied as a person's would be: the `changes` row has the decision as its cause and, in `also`, the lesson and `{kind: record, input: <the list's hash>,
  id: <entry>}`; the `read` row of the decision says `under: {entry, level}`. Otherwise the decision is `counts-for-nothing` and its `unused` row says `counts for nothing: ` and the
  rule's own reason, word for word, with a list or without one. A list and a level are read, never `unused`, and none of their texts is shown.
  Example, invented: a list `ACTIONS-0001` with the entry `ACT-01` (accept, library goals, kind goal, change `retire`, role `loop-manager`, from `routine`) and a level `routine`; the model
  `model:helper`, as `loop-manager`, accepts the lesson `PRP-0001` ("Retire GOAL-LOE-0002-E-02") under `ACT-01` at `routine`: the goal is retired, cause `dec-1`, also `PRP-0001` and `ACT-01`.
  With `from_level: raised` the same decision counts for nothing. `goals-authority/1` is a different record from `hub-actions/1`: the authority record states who holds a role and which
  decisions that role may take; the hub's list states what a role may decide at a level, and a decision counts under it. They are not merged and neither stands in for the other.
- **Rows about one item** (revision 6). When two or more rows that came from lessons or proposals (waiting, or applied in this document) concern the same item, the item carries one `beside` row
  `Also about this item` for each, `{label, id, text}` with no `input` (`id` is a row of this document: a waiting row's ID, or the item an applied change is about), made afresh for each document and never carried, and the document holds, for each such item, ONE gap for a person, `these concern <ID> and may not all be wanted` (closing `decide which of them is wanted; deciding one does not decide the other`), with `items` the row IDs (`GAP-same-item-<ID>`), only while at least one of them still waits.
  GOALS chooses between none of them, and deciding one does not decide the other. A lesson names an existing item of GOALS in `concerns` as `goals:<ID>`; that item, not the new row it becomes, is what it concerns.
- **Rank of a line.** A `goals-line/1` record may state `rank`: a whole number of 1 or more, 1 the most important; two lines may share one. `phase` lays it beside the line's item as one `beside`
  row labelled `Rank`, text `<n>, where 1 is the most important` (for example `2, where 1 is the most important`), `input` the line record's hash and `id` the record's ID; it prints as `LOE-0001: Rank: 1, where
  1 is the most important`. Where the record states none, nothing is said and the document is the one made before. Anything else than a whole number of 1 or more (zero, a negative, a text, a flag, a fraction) is read as
  stating none, with an assumption `ASM-rank-<line ID>`, and `goals check` names it as a `RANK` problem. A row is outside the item's hash, so a changed rank is the replaced row (it cites the record), never a `changes` row.
  GOALS does nothing else with it: it does not sort by it and does not judge it. A line item of a retired line has no row. One small example, `goalslib/data/phase-examples/ranked/`, shows it.
- **Folders** are every file under them (revision 5.1); `rests_on.member` is the record's own hash. A catalogue is a positional input like any other.
- **`unused`**: what was understood and set aside (an outcome that records no value of a measure here, an EVAL ledger with no row for one, a
  model's decision) with `fault: false`; what could not be used at all with `fault: true`. The exit code is 3 for those.

What this module does NOT say: whether a goal is met (a `beside` row is a recording, not a verdict), which library item to use, or which task
serves a goal beyond naming the tasks it rests on: PLANS matches by `concerns` and reads each task's role in the Strat2Task document.
