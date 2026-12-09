# Revision 6 of part 17: delegated decisions

Date: 2026-12-09. Approved design (`docs/slice-2.md`, section 6, build 3, with its ride-alongs). This file is the
spec; `docs/contract-17.md` takes its rules in as revision 6, patch 0, and `docs/decisions.md` records them.

## 1. What changes, in one paragraph

Through revision 5 a decision counted only when a `person:` made it. From revision 6 **a decision counts when a
person made it, or when its maker was allowed to make it by a list of authorized actions at the level in force.**
HUB is handed that list and that level. It computes neither, and it knows nothing about what raises a level. With no
list handed in, nothing changes: only a person's decision counts. A person's decision always counts, whatever the
list says. Nobody but a person writes the list or sets a restraint.

## 2. The two inputs

Both are family records, kept in the case under `authority/`, handed to a phase like any other input, named in
`built_from`, and hashed like any record.

### `hub-actions/1`: the authorized actions

    schema = "hub-actions/1"
    id = "ACTIONS-0001"
    issued_by = "person:owner"          # must be a person; anything else and the whole list counts for nothing
    made_at = "2026-12-09T09:00:00Z"
    levels = ["routine", "raised", "emergency"]     # the list's own words, lowest first; at least one

    [[action]]
    id = "ACT-01"
    what = "Accept a lesson that adds a prerequisite to a plan step"
    decision = "accept"                 # accept | reject | either
    library = "plans"                   # the module whose row is decided; "*" is any
    about_kind = "step"                 # optional: the kind of the item the row concerns; absent is any
    change = "add-prerequisite"         # optional: the lesson's `Change` word; absent is any
    role = "loop-manager"               # the role that may; "*" is any role
    from_level = "routine"              # allowed at this level and every higher one
    tell = "after"                      # after | now
    checked_by = "hub decide check"     # the check that enforces this entry, or "nothing"

    [[restraint]]
    id = "RST-01"
    what = "No delegate retires a goal or changes a limit"
    library = "*"
    about_kind = "goal"                 # same matching keys as an action; absent is any
    never = true                        # or: only_within = "words a person reads"
    checked_by = "hub decide check"

- `tell = "after"` is the owner's pre-approved action; `tell = "now"` is a pre-coordinated one.
- A restraint with `never = true` overrides every action. A restraint with `only_within` words cannot be checked by
  code: it is read as a restraint that applies (ask first), and wherever it is shown it is shown as **advisory,
  checked by nothing**.
- `checked_by` is required on every action and restraint. `nothing` is a legal value and is always shown. No
  document may call an entry enforced on the strength of its wording.
- Unknown keys are kept and noted. An entry with an unknown `decision`, `tell` or level word is not usable: it never
  allows anything, and the reason is stated.

### `hub-level/1`: the level in force

    schema = "hub-level/1"
    id = "LEVEL-0001"
    level = "routine"
    set_by = "person:owner"             # a stated claim, as every principal is
    made_at = "2026-12-09T09:00:00Z"
    reason = "one line"                 # optional

- The level in force for a decision is the newest `hub-level/1` handed in whose `made_at` is not later than the
  decision's `made_at`. None: the lowest word of the list's `levels`. A level word the list does not hold: the lowest,
  with a note.
- HUB does not judge who may set a level. What sets it is the hub's own business upstream of this record.

## 3. The decision record gains three keys

`phase-decision/1` (all optional; a record without them reads as today):

| Key | Meaning |
|---|---|
| `origin` | `directed` (the maker decided unprompted), `recommended-approved`, `recommended-modified`, `recommended-rejected` (something was recommended to the maker and this is what the maker did with it), `delegated` (made under an authorized action). Absent: `not stated`. |
| `as_role` | the role the maker claims to hold, a plain token. A stated claim: who holds a role is private and is not checked here. |
| `under` | `{actions: <id>, actions_sha256: <hash>, entry: <ACT id>, level: <word>}`: required on a decision whose maker is not a person. |

`hub decision new` fills `under` when `--under ACTIONS-FILE --entry ACT-ID [--level-from FILE...]` is given, and
offers the `origin` words in the form's comments.

## 4. The rule: does this decision count

One function in the spine (`records.py`), used by every module and by both checkers, so no two modules disagree:

    counts(decision, about_item, inputs) -> (yes | no, reason, entry or none)

In order:

1. `by` is `person:...` : **yes**, reason `a person decided`. (A person always overrules; no list is consulted.)
2. No `hub-actions/1` among the inputs: **no**, `no list of authorized actions was handed in`.
3. The decision has no `under`, or `under.actions` / `under.actions_sha256` name no list among the inputs: **no**.
4. The list's `issued_by` is not a person: **no**.
5. Any restraint matches the decision (library, `about_kind`, `change`, where given): **no**, naming the restraint.
   An `only_within` restraint that matches: **no**, `a restraint applies that only a person can read`.
6. `under.entry` names no usable action of the list, or the action does not match: the `decision` word, the
   `library` (the decision's `about.library`, or the receiving module for a lesson), the `about_kind` (the kind of
   `about_item`, where the entry gives one), the `change` (where the entry gives one: the lesson's `Change` row),
   the `role` (equal to `as_role`, or `*`): **no**, naming what did not match.
7. The level in force (section 2) is below the action's `from_level` in the list's order: **no**, naming both.
8. `under.level` differs from the level in force: **no**, `the decision names a level that was not in force`.
9. Otherwise **yes**, reason `allowed by <entry> at level <word>`.

A decision that does not count is read `counts-for-nothing` with the reason, as today. One that counts under an
entry is applied exactly as a person's would be; the module cites the decision as cause, and in `also` the list
(`{kind: "record", input: <the list>, id: <entry>}`). The `read` row for it carries `under` (the entry and the level).

## 5. What a module must do

- Read `hub-actions/1` and `hub-level/1` among its inputs (kinds the registry lists; never `unused`).
- Call `counts` for every decision it reads. Nothing else about applying a decision changes.
- **Rows that concern the same item.** When two or more of a module's own rows that came from lessons or proposals
  (waiting, or applied in this document) concern the same item of its document, each carries a `beside` row
  `Also about this item` naming the others (ID and text), and the document holds ONE gap for a person:
  `these concern the same item and may not all be wanted` with `items`. The module does not choose between them.
  Deciding one does not decide the other.
- `describe --json`: `phase.decisions = "delegable"`.

## 6. What HUB does

- `hub case add CASE authority FILE...` files the list and level records (checked first).
- Hand-in rules `authority:actions` and `authority:level` (every level record, name order).
- `hub decide check DECISION DOCUMENT [INPUT...]` prints the answer of `counts` with its reason, exit 0 counts,
  1 does not. This is the check `checked_by` names.
- `hub decide who DOCUMENT ROW [INPUT...]` says, for a row that waits, who may decide it now: the owner always; and
  each action entry that would allow a delegate at the level in force (its role, its `tell`), or why none does.
- **Telling.** When `hub case add` files a decision that counts under an entry: `tell = "now"` writes a
  `phase-notice/1` into `records/notices/` at once (what was decided, about what, by whom, as what role, under which
  entry, at which level); `tell = "after"` writes nothing then. `hub case status` lists both under
  `decided under delegation`, newest first, the `now` ones marked `told at once`. Delivering a notice is not HUB's.
- **Owed decisions.** `needs_back: decisions` no longer treats every waiting row alike. A row a delegate may decide
  at the level in force is `owed by <role> (may decide under <entry>), or the owner`, and does NOT stop
  `hub loop run`. A row only the owner may decide is `owed by the owner` and stops it. With no list in the case,
  every waiting row is the owner's, as before.
- `hub case status`: rows that wait are grouped by the item they concern where two concern the same one.
- The version check compares revision 6.

`phase-notice/1`: `id`, `about {library, item, item_sha256}`, `decision`, `by`, `as_role`, `under`, `made_at` (the
decision's), `text` (one line).

## 7. What LEARN adds

- For a case, from the decisions handed in: for each maker, how many carry each `origin`, and the share
  approved / (approved + modified + rejected). It is shown as counts. Where the share is 0.7 or more over at least
  five such decisions LEARN adds a `look` addressed to the hub (`for: hub`, `asks: attention`): "most of what was
  recommended to <maker> was approved as it stood: look at whether it is being examined." It is a thing to look
  into, never a fault and never a cause. The two numbers are LEARN's stated defaults.
- The `beside` label for the grade becomes `Intent grade` (EVAL's `Intent` is the wanted intent; the two are
  different things).

## 8. Checks, kit, examples

- Both checkers know the three new keys, the two new records and `phase-notice/1`, and run `counts` (the
  independent checker by its own code, from this file alone).
- Kit rules, each with the reference module:
  `a-delegates-decision-counts-under-an-entry-at-the-level-in-force`,
  `a-delegates-decision-below-the-level-counts-for-nothing`,
  `a-restraint-overrides-an-action`,
  `a-list-no-person-issued-counts-for-nothing`,
  `a-persons-decision-counts-whatever-the-list-says`,
  `rows-about-the-same-item-are-named-beside-each-other`.
  The older rule `a-models-decision-about-a-lesson-counts-for-nothing` stays and means: with no list handed in.
- The five-module walk gains, in cycle 2: a list with one action (accept a lesson that adds a prerequisite, from the
  lowest level, role `loop-manager`, `tell = "now"`) and one restraint; a level record; the model's decision made
  under that entry about a second such lesson, which now COUNTS and is applied with a notice; a model's decision
  about the plan-first lesson, which no entry allows and which still counts for nothing; and the owner's decision
  as before. The retire proposal and the accepted prerequisite on the same step show `Also about this item`.

## 9. Not in this revision

What raises or lowers a level. Lists of assets. Who holds a role. Delivery of notices. Gates on executing anything
(slice 4 reads this same list). The orient check.

## 10. Patch 1 (revision 6, patch 1): what the five libraries found

Date: 2026-12-09. Rulings on what adopting revision 6 turned up. `part17_patch: 1`.

- **P1. The item a decision concerns is the EXISTING item the lesson names.** For a decision about a lesson, the
  concerned item is found in this order: (1) each entry `<receiving token>:<ID>` of the lesson's `concerns` that names
  an item of the receiver's document (or of the earlier document it carries from); (2) failing that, the item of the
  receiver's row the lesson became. So a lesson that adds a prerequisite to STEP-0003 concerns the step, kind `step`,
  though the row it becomes is a new limit. Where a lesson names several such items, an entry allows the decision
  only if every one of them fits. Where none can be found, an entry that gives an `about_kind` does not fit, and the
  reason says the item could not be told. The same reading serves the same-item rule.
- **P2. A lesson about an existing item of the module it is for names it in `concerns`** as `<token>:<ID>`. Naming it
  only in a `beside` row is not enough. The kit holds LEARN to it for a proposal whose `beside` rows name an item of
  another module.
- **P3. `Also about this item` names rows of THIS document.** Such a `beside` row is `{label, id, text}`: `id` is the
  other row's ID in this same document, `text` its text, and it carries no `input`. Both checkers check the ID is a
  row of the document. These rows and the gap are made afresh for every document and never carried. The gap's
  `items` are the row IDs.
- **P4. Which rows are beside each other.** Rows that came from lessons or proposals and are waiting or applied in
  THIS document. A row applied in an earlier document and only carried is not named: by then it is an item like any
  other. The gap is raised only while at least one of the rows still waits. Known limit: a lesson accepted in one
  cycle and a proposal about the same item in a later cycle are not named beside each other; the status page shows
  the item with both.
- **P5. One wording.** A decision that does not count carries the reason `counts` gave, word for word, with a list
  handed in or without one. (The older words "a decision counts only when a person made it" are gone.)
- **P6. A decision that is not well formed** (`records.problems` finds a fault) is not asked of `counts`: it is
  `unused` with `fault: true` and the problem, and has no `read` row. Both checkers accept exactly that.
- **P7. A decision whose lesson is not handed in** is read as it was before revision 6; `counts` is asked only when
  the lesson is there to say what it concerns.
- **P8. The kit** also fails a module that leaves a `hub-actions/1` or `hub-level/1` under `unused`; its same-item
  rule exercises a lesson that becomes a NEW item and names an existing one in `concerns`; and it says
  `not run: <why>` for the delegation rules of a module with `phase.lessons: "none"`, which section 8 now states.
- **P9. The plain decision form** offers the `origin` words in its comments, as section 3 says.

### Patch 1, corrected the same day

- **P4 was first written wider** (it also named rows applied earlier and still carried). It reads above as it now
  stands.
- **Where the rows sit.** On the concerned item, where it is an item of the document, naming every such row; the kit
  holds this. A module may also put them on each row, naming the others.
- **How a person reads them.** `Also about this item: <ID>: <text>`, once per other row; a gap reads as two sentences.

## 11. Patch 2 (revision 6, patch 2): what the walks showed a person

Date: 2026-12-09. `part17_patch: 2`. Two rulings; both change words a person reads and how the checker reads text,
nothing about what counts.

- **Q1. The checker never blanks part of the document's own time.** Before 17.8 scans the text for clock times,
  paths and names, it sets aside the strings it must not judge (handed-in `beside` texts, carried rows, names). A
  short one (a `beside` text `1`) was blanked wherever it occurred, also inside `made_at`, and the scan then found
  a broken time and reported it. From patch 2 every occurrence of the document's `made_at` is kept whole: the text
  is cut at each occurrence of `made_at`, the set-aside strings are blanked in the pieces only, and the pieces are
  joined again with `made_at`. Both checkers do the same, the independent one by its own code. A short or bare
  number in a `beside` text is then legal. Nothing else about what is set aside changes.
- **Q2. The same-item gap names the item.** Its text is `these concern <ID> and may not all be wanted`, where
  `<ID>` is the item they concern, as P1 finds it; where they concern an item that is not in the document, the
  `<token>:<ID>` the lessons name. Its `closes` is `decide which of them is wanted; deciding one does not decide the
  other`. `items` stays the row IDs. The kit checks the new words; the status page says
  `<n> rows concern <ID> and may not all be wanted` (it already did).
