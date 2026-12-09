# The family contract, part 17: phase documents

Date: 2026-12-08. **Part 17, revision 6, patch 2.** Status: built in HUB slice 1; amended the same day by the designer's rulings (`docs/decisions.md`,
"Rulings on part 17, 2026-12-08"), again after the first two adoptions by the amendments of "Amendments to part 17 after the first two
adoptions, 2026-12-08" (A1 to A12, which make revision 2), and again after three adoptions by the changes of "Revision 3 of part 17,
2026-12-08" (C1 to C16, which make revision 3), and again after five adoptions by the changes of "Revision 4 of part 17, 2026-12-08" (D1 to
D13, which make revision 4), and by five small fixes, "Revision 4.1 of part 17, 2026-12-08" (E1 to E5; `part17_revision` stays 4 and `hub describe --json` adds `part17_patch: 1`), and after the first walk of one story through the five real libraries by the changes of "Revision 5 of part 17, 2026-12-08" (E1 to E10 of that section, which make revision 5: `part17_revision` is 5 and `part17_patch` counts from 0 again; "E1" of revision 5 is never the E1 of 4.1). A library says which revision its vendored spine follows; `hub describe --json`
prints the revision (`part17_revision`) and the patch (`part17_patch`; 6.0 is revision 6, patch 0: "Revision 6 of part 17, 2026-12-09" in `docs/decisions.md`, `docs/revision-6.md`, delegated decisions; 5.2 is patch 2: "Revision 5.2 of part 17, 2026-12-08" in `docs/decisions.md`, H1 to H7). This part is added to the shared contract every library carries. HUB holds the one copy the others
are tested against. Every shape a library writes is named here exactly; where a rule is a numbered clarification it is in 17.12.

## 17.1 What a phase module is

A phase module is a function. It is handed documents. It hands back one Markdown document for an operator or an
agent to act on. It keeps nothing.

- Any module may be called at any time, on its own, with whatever the caller has.
- It takes no action, reads no clock, and gives the same bytes for the same inputs.
- The order modules are called in belongs to a LOOP. Loops are data (LOADOUT). A HUB runs them: the workbench,
  another agent framework, or a person at a shell. The hub chooses where documents are saved, supplies the time,
  keeps the case, and is the only place anything is executed.
- **schema first.** A module is built around complete input in the family's schemas. That is the normal case:
  the owner automates it. Handed that, the module produces its full output: a course of action, an analysis, a
  scoring guide.
- **imperfect input gives an honest best effort.** When something is missing or is free text, the module
  still produces the best output the data allows. It states every ASSUMPTION it made to proceed and every GAP it
  could not settle, and what would close each gap. Nothing honest is refused for being incomplete.
- **what a module draws on.** Its inputs; its own reference content; the catalogues of the other libraries
  (what hunt plans, measures, checks and rules exist); and, where it has one, a sibling it may ask (17.10).
  A module does not invent content that none of those hold. What it cannot ground, it lists as a gap.
- **A module prepares; people and agents act and decide.** It recommends, and says what each recommendation rests
  on. It does not score, judge or approve.

## 17.2 The command

    <command> phase [INPUT ...] [--case ID] [--made-at TIME] [--out DIR] [--context DIR] [--json]

| Argument | Meaning |
|---|---|
| `INPUT` | zero or more files or folders, in any order, of any kind in 17.4. A catalogue snapshot is an input like any other, handed in positionally in every module (revision 5, E8); a module may also accept `--catalogue FILE`, an older spelling of the same thing, which gives the same bytes |
| `--case ID` | the case or effort this belongs to: a name or number the hub chose; optional |
| `--made-at TIME` | when this was made, a real UTC time `YYYY-MM-DDTHH:MM:SSZ`; the hub supplies it; any other value is exit 2 |
| `--out DIR` | write the document into DIR under the name of 17.6 and print that NAME, never a path; a module that asked a sibling also writes each answer it obtained beside the document (17.10, D9). Needs `--made-at`; without one, exit 2 |
| `--context DIR` | the private overlay, as today |
| `--json` | print only the data block as one canonical line, for a program (also with `--out`) |

A library's existing verb for this (`plan`) stays as another name. The record commands stay as they are. `<command> phase --help` prints usage and exits 0 in every module, and makes nothing (revision 5, E8).

**exit codes.** Gaps and assumptions are normal and are not a fault.

| Code | When |
|---|---|
| 0 | a document was made and no `unused` row has `fault: true`, whatever it lists as assumed or as a gap |
| 3 | a document was made and at least one `unused` row has `fault: true` |
| 1 | a check failed, or the file to write already exists |
| 2 | a bad argument, or a path that does not exist |

Exit 3 is decided by the `unused` rows with `fault: true` and by nothing else. A row has `fault: true` for exactly these: an input that
could not be read or used at all (unreadable, too large, not text, a record whose schema is not listed, a document whose data was changed
by hand); a cut at a limit (a text cut at 400 characters, a folder cut at 1000 members); a document handed in whose text was changed by
hand (its data is used). Everything the module understood and set aside is `fault: false`: a decision by a model, an outcome handed to a
module that is not EVAL (unless a `beside` row names it, 17.12.31), an earlier document of its own, a proposal or decision for another module, a record whose ID another record also
holds.

## 17.3 The document

One Markdown file. Text for a person first. The exact data last, in one fenced block labelled `json phase-document/1`.
Everything above the block is rendered from the data, the same bytes every time.

**the text.** The first line is `# ` and the headline. The second paragraph is one line:

    Module <token> <version>. Case <case, or "none">. Made <made_at, or "time not given">.

Then the sections, in this order, each under exactly this heading line. Every section is printed, even when it is empty (it then holds one
line saying so). Section 1 is the headline and has no heading line. What needs a person comes first.

| # | Heading line | Holds |
|---|---|---|
| 1 | (the first line) | the headline: what this is and what it asks of the reader, in one line |
| 2 | `## 2. Needs a person` | every decision waited for and every gap a person could close, each in one line |
| 3 | `## 3. What to do` | the course of action, analysis or guide: the items, in order, with recommendations marked as such |
| 4 | `## 4. Assumptions` | what the module took as true in order to proceed, and why |
| 5 | `## 5. Gaps` | the gaps for the hub or a module, in a table with what would close each; a gap for a person is printed once, in section 2, and a last line says how many (C5) |
| 6 | `## 6. What changed since the last one` | every item added, changed or retired, each with its cause; proposals not yet applied |
| 7 | `## 7. Asked of other modules` | what was asked, and the answers that came back (17.10) |
| 8 | `## 8. What it was built from` | the inputs; decisions and lessons read; anything not used and why; suggested timing |
| 9 | `## 9. Data` | the heading line, a blank line, then the block |

**rules for the reader's sake**:

- What is the same for every item of a kind is printed once, in a short legend, never on each item.
- **The legend goes after the work (A1).** An item may carry `legend: true`: words, rules, definitions, anything that explains how to read or
  act on the other items. In "What to do" the actionable items (those without `legend: true`) are printed first; then, when there is any
  legend item, one sub-heading line `### How to read this` and the legend items under it. A legend item is never printed before an
  actionable item, and an actionable item never after the sub-heading. Legend items do not count toward the two screens of sections 1 to 5.
- Hashes and hash prefixes appear only in the data block and in section 8 (a row marked `carried` is exempt, 17.8).
- Rows that are alike are a table, not a list of bullet groups.
- **Grouping (A10).** Items that concern the same thing are grouped under it, by `group` (below). Items are printed group by group first
  (R9): the items with no heading, then each heading in the order of its first item; inside a group, table by table, one table for each kind
  of the group's top-level items in the order the kinds first appear. An item whose `group` is the ID of another item is printed in the
  table of that item, directly under it (its ID cell starts with `↳ `), never in a separate table far away: a lead is printed with its
  steps beneath it. A table has the columns ID and What; Kind only when the table holds more than one kind; State only when not every row is
  `current`; Concerns only when any item of the table has `concerns` (its entries joined by `, `; C12: `Concerns` is
  never a `shown` label, and a module does not hide `concerns` in `detail` as a string); then one column for each distinct `shown` label of its rows,
  **at most four (D11)**: the first four, in the order the module gives them (below).
- **Lanes (D6).** An item may carry `lane` (Rows). Within a group the items with no lane are printed first; then each lane, in the order of its first
  item, under its heading, a line of its own, `*<lane>*` (the lane's text between two asterisks), and under it the tables of the lane's items, table by table
  as above. An item grouped under another item (its `group` is that item's ID) is printed with that item, in its lane; it carries no `lane` of its own.
  `lane` says where an item is listed, not what it is: it is not in the item hash and a change in `lane` alone is not a `changes` row (like `beside`).
  A module that sets a lane from a handed-in record (for example `Already done by record` for a step that an outcome says was done) names that
  record in the item's `beside` (17.3, C1), so that a reader sees why. It lets what was done decide where an item is listed and never what the item says.
- **A narrow table (D11).** In a table at most FOUR `shown` labels become columns. When a table's rows hold more than four distinct labels, the first
  four, in the order of the rows and of the module's own order within a row, are the columns; every other `shown` row is printed on the line under the
  table with the `beside` rows (next rule). A recommendation's `because` is never a column either: it is printed on that line, with the label `Why`.
- **What is printed from an item (A3).** `detail` is data for programs and is never printed. An item may carry `shown`: a list of `label` and
  `text` pairs that the module wants a reader to see beside the item (for example label `For`, text `plans`). The renderer prints `shown`
  as extra table columns, one column for each distinct label within a table, at most four (D11), the rest on the line under the table, and nothing
  else of the item but its ID, text, state, `concerns`, reason (on that line) and `lane`. The checker looks for each `shown` text and label in "What to do".
- **Success is stated only where there is something to state (A6).** A "what success would look like" text is printed only for an item that
  carries a `measure` or a `shown` row labelled `Success`. A constant such as "as worded" on every row is not printed. The renderer prints
  what `shown` holds and nothing more: this rule is for the module that composes the `shown` rows (EVAL's guide, or any module that
  states success).
- **What was handed in about an item (C1, D11).** `beside` rows are not table columns, so that the tables stay narrow. Under the last table of a
  group, one line for each item of that group that has any of these, in the order the items are printed, each exactly
  `<ID>: <label>: <text>; <label>: <text>`: the item's ID, then, joined by `; `, in this order: each `shown` row of the item whose label is not a
  column of its table (D11), as `<label>: <text>`; for a recommendation `Why: <because>`; each `beside` row in the order of the rows. A
  `beside` text is cut at 200 characters; a cut text ends with a counted note ` [N more characters]`, N being the number of characters left out; a `shown` text and a `because` are never cut.
  `shown` stays for what the MODULE says about its own item (it is in the hash); `beside` is what the inputs say about it (it is not).
  The checker looks for each `shown` row as a cell of its item's row, under the column of its label, or as a part of the line, and for the end of the
  line (`Why: ...` and the `beside` rows) exactly.
  Every `beside` row is carried text: exempt from the hash rule and from the scan for a path, a name or a clock time, like a `carried`
  row (17.8), and so is its text as printed, cut or not. The checker looks for the line.
- **The line under a table belongs to that table (4.1, A4).** The line `<ID>: ...` of an item (above) is printed directly under THE TABLE whose
  row names the item: after that table and before the next lane heading, table heading or group heading, never after a later lane's table. A
  group with several lanes or several tables has the lines of each table under that table.
- **A proposed child is listed once (4.1, A5).** An item in state `proposed` whose `group` is the ID of another item of the same part (work or
  legend) is not a row of any table: it is printed under "Needs a person" (section 2) and, under its parent, only as the last part of the
  parent's line under the table, `Proposals: <ID>: <its text>, <ID>: <its text>` (5.2, H3: each child as its ID, a colon and its text, cut as a `beside` text is, at 200 characters with a counted
  note, so that a proposal's own words are not lost; the children in the order of `items`, joined by `, `; the part follows `Why` and the
  `beside` rows, joined by `; `). A line of 5.1 with the bare IDs (`Proposals: <ID>, <ID>`) is still read by both checkers, so that the five libraries pass until they take this patch. A rule that expects "a table row for every item" (the kit's `legend-after-the-work`, a checker's) accepts a proposed child
  that is on its parent's line instead. A parent with such children has that line even when it has nothing else for it. A proposed item that is
  itself a parent, or whose parent is such a child, stays a row.
- **A row that lists IDs prints them after its text (revision 5, E5).** A gap, or a row of section 2 for a gap, that carries `items` is printed as
  `<text>: M-01, M-02, M-03` (the IDs in the order of `items`, joined by `, `), in the same cell as its text. A long line is a line that wraps: it
  counts as the lines it wraps to (the rule of a screen, below). An `unused` row that carries `count` and `names` is printed in section 8 as
  `<name> (<count> inputs: <first names>)`, with `, ...` after the names when `count` is more than the names listed.
- **A gap is printed once (C5).** Section 2 lists the gaps whose `for` is `person`, with what closes each (derived: below). Section 5
  lists the other gaps (for `hub` or a module) in its table, and ends with one line
  `N gap(s) for a person are listed under "Needs a person".` exactly when N, the number of gaps for a person, is more than 0: the words are
  those, with `gap(s)` and `are`, whatever N is. When there is no gap at all, section 5 says `No gap.`; when every gap is for a person it
  holds that line alone. `gaps` in the data still holds them all.
- A proposed item or change is printed under the sub-heading for proposals, never as applied (17.5, 17.8): see "What changed".
- A screen is 40 lines of at most 120 characters (a longer line counts as the lines it wraps to). The text of sections 1 to 5 is meant
  to fit on two screens, 80 such lines, counted from the first line to the line before the heading of section 6, trailing blank lines
  not counted, and the legend (from the line `### How to read this` to the line before the heading of section 4) not counted. A longer
  document is a note for the checker, not a problem; a library's own test may make it a failure.
- The layout of the tables and legends is the module's own. The checkers look for what the data holds (IDs, texts, markers, headings), not
  for a layout, and never for the words of a text (17.8).

**the data block**, one canonical JSON line (17.4 says what canonical is):

| Key | Needed | Meaning |
|---|---|---|
| `schema`, `library`, `version` | required | `phase-document/1`; the module's token in the registry (never an alias); its version |
| `case`, `made_at` | required | what the hub gave; each a text or null. `case` is written as a text even when it is a number |
| `headline` | required | the text of section 1 |
| `built_from` | required | one row per input (rows below) |
| `revised_from` | required | the earlier document of this same module among the inputs: its name and data hash; or null |
| `items` | required | the content (rows below) |
| `assumptions` | required | each with an `id`, the assumption in one line, and what it stands for |
| `gaps` | required | each with an `id`, the gap in one line, `closes`: what would settle it, and `for`: `person`, `hub`, or a module token |
| `for_a_person` | required | the rows of section 2, derived (below) |
| `changes` | required | the items that differ from `revised_from`, each with a `cause` (17.5) |
| `proposed` | required | changes and new items that are a judgement and wait for a decision (17.5); they are not in `changes` until applied |
| `asked`, `answers` | required | each question has an `id`, the module asked, and the question; each answer names the question and the hash of what came back |
| `read` | required | decisions and lessons found among the inputs that concern this document, each with what was done about it |
| `unused` | required | inputs not used, and why; each says whether it is a fault (17.2); an input used only as an earlier version has `role: earlier` |
| `suggested_timing` | required | timing the module would suggest, each labelled a suggestion |
| `text_sha256` | required | the SHA-256 of the text above the block: the UTF-8 bytes of the file from its first character up to, not including, the opening fence line of the data block, line ends as `\n`. It is covered by `sha256` |
| `view_of`, `view_for` | optional, together | present only in a view (below): the data hash of the full document, and the reader it was narrowed for |
| `supersedes` | optional | `{name, sha256}` or null (C8): this document starts fresh and replaces that earlier document of the same module; absent means null |
| `incorporates` | optional | a list of `{name, sha256}` (C8): earlier documents whose items were taken in |
| `not_carried` | present exactly when `supersedes` is not null | the rows of what a superseding document left out of the one it replaces (C8) |
| `not_taken_in` | present exactly when `incorporates` is not empty (D10) | the rows of what a document that takes in other documents did not take in from them; possibly `[]` |
| `arguments` | optional | an object of the module-specific arguments that changed what the document says (C15) |
| `sha256` | required | SHA-256 of the canonical JSON of every key above, `text_sha256` included. this, the DATA HASH, is "the hash of the document" wherever another record names one. Editing the text does not change it; it does make `text_sha256` stop matching |

A required key is present, and a list with nothing in it is `[]`. An optional key is absent unless it is used. No other key is allowed. **A
document whose data block has a key this table does not give, or lacks a required one, is not a whole phase document (C10):** checked as a
file it is a problem, in both checkers; handed in as an input it is `unusable`, listed under `unused` with `fault: true` (17.4), in both.

**text_sha256 and the hand edit.** A reader recomputes `text_sha256` from the file. A mismatch means the text was changed by hand and the
data was not. It is a note, never a problem; it is an `unused` row with `fault: true` for whoever is handed that file; that reader still
uses the data (17.2, 17.4). So no shared renderer is needed: a checker needs only the text and the data. A document with no
`text_sha256` is a problem for the independent checker.

### Rows

Every row has exactly these keys and no other. `?` marks a key that may be absent. A key that is absent is absent, never null, except
where "or null" is said. Every text is one line (17.12.1). A row that has a `text` may also carry `carried: true` (17.8).

| Row | Keys | Meaning |
|---|---|---|
| `built_from` | `{name, kind, sha256, members?, view_of?}` | `name`: the input's name as given, no folder path. `kind`: one of `phase-document`, `record`, `folder`, `catalogue`, `answer`, `text`, `unusable`. `sha256`: the input's hash (17.4). `members`: for a folder, and only a folder, the count of members read. `view_of`: for a `phase-document` that is a view (below), and only then, the data hash of the full document it views |
| `revised_from` | `{name, sha256}` | the name of the earlier document and its data hash |
| item | `{id, kind, text, state, detail?, group?, rests_on, recommended?, because?, legend?, shown?, measure?, beside?, concerns?, under?, lane?, for?, asks?, sha256}` | `id`: the library's own shape, a plain token. `kind`: the library's item kind. `text`: one line. `state`: `current`, `proposed` or `retired`. `detail`: one line of data for programs, never printed (17.3, A3). `group`: see below. `rests_on`: a list of `{input, id}` rows (below). `recommended`: `true` or absent; with it `because`, one line, the reason; `because` is present only with `recommended`. `legend`: `true` or absent: the item explains how to read or act on the others (17.3, A1). `shown`: a list of `shown` rows, what a reader sees beside the item. `measure`: a `measure` row. `beside`: a list of `beside` rows, what a handed-in record says about this item, outside its hash (C1, below). `concerns` (C12, D12): a list of entries, each ONE token (no space): a `<token>:<id>` reference (the token of a module of the registry, a colon, an ID; the ID may itself hold colons, so it is split at the FIRST colon) or a subject word of letters, digits and hyphens, what the item is about in the terms other libraries use; present only with at least one entry, none twice; in the hash (sorted). `under` (C13, D12): a list of the IDs of other items of the SAME document that this item sits under (its parents: an effect under its objective, a task under its effect and its objective); present only with at least one ID, none twice; in the hash (sorted); `group` stays the one rendering parent and, when it is the ID of an item, is one of `under`. An item that sits under an item of an UPSTREAM document says so with a `rests_on` row (never with `under`, which names items of this document only) and may use `group` as a heading text. `lane` (D6): a short heading text (one line, at most 60 characters) under which the item is listed within its group, for example `Already done by record`; NOT in the hash and not a `changes` row; an item grouped under another item carries none (17.3, "Lanes"). `for` (D7): the token of the module the item is addressed to (a lead for `plans`); a module token of the registry, never an alias; in the hash only where present. A module that receives an item reads `for`, never a shown label. `asks` (5.2, H1): only on an item that has `for`: `change` (the item asks the module to change something: it becomes the module's own `proposed` row and waits for a decision) or `attention` (the item asks only to be read: it is never a decision); in the hash only where present. An item with `for` and no `asks` is read as `attention`. `sha256`: the item hash (below) |
| `shown` row | `{label, text}` | `label`: one line of 1 to 40 characters, not `ID`, `Kind`, `What`, `State` or `Why`, and used once in the item. `text`: one line, not empty. In an item that is not `carried`, a `text` holds no hash-like run (7 or more hex digits in a row, at least one of them a digit): a hash or an ID of a line is shown only in a `carried` row |
| `beside` row | `{label, text, input?, id?}` | something a handed-in record or document says about the item: an outcome, an issue, an earlier score, an answer (C1). `label`: one line of 1 to 40 characters (it may repeat within an item). `text`: one line, not empty. `input`: the hash of the input it came from, as in `built_from` (a folder member's hash is allowed). `id`: where the record has one, its ID in that input (one line, not empty). `input` is required except on a row labelled `Also about this item` (6.1, P3): that row is `{label, id, text}` with NO `input`; `id` is the ID of another row of THIS document (a `proposed` row, or the item a `changes` row is about) and both checkers check it is one |
| `supersedes` row, `incorporates` row | `{name, sha256}` | the name and the data hash of the earlier document (as `revised_from`) |
| `not_carried` row | `{item, text, why, by?}` | C8. `item`: the ID of an item of the superseded document. `text`: that item's text, carried. `why`: `no-longer-serves-a-goal`, `done-by-record`, `replaced`, `superseded-by-decision` or `not-re-derived`. `by`: for `replaced` the ID of the new item; for `done-by-record` and `superseded-by-decision` the ID of the record or decision (it is among the inputs); for the other two it may be left out. The row is carried text (like a `beside` row) |
| `not_taken_in` row | `{from, item, text, why}` | D10. `from`: the data hash of an incorporated document (one of the `incorporates` rows). `item`: the ID of an item of that document. `text`: that item's text, carried. `why`: `serves-no-goal`, `done-by-record`, `no-longer-in-the-catalogue`, `replaced` or `not-re-derived`. The row is carried text (like a `not_carried` row) |
| `measure` row | `{id, kind, indicator, target, target_in_words}` | a measure an item carries, so that any module hands EVAL one. `id`: a plain token. `kind`: `mop`, `moe` or null (C6, D12): a measure whose `kind` is null is no measure for a module that needs the kind (it is not read as `mop`, nor as `moe`), and that module says so in a gap worded `measure <id> does not say whether it measures performance or effectiveness`. `indicator`: one line, not empty. `target`: a whole number, `true` or `false`, an object of the keys `op` (`at-least`, `at-most` or `equals`) and `value` (a whole number), or null. `target_in_words`: one line or null. A decimal target is null, with `target_in_words` saying it; the family has no floating-point number. The renderer does not print a `measure`: a module that wants one read puts it in `shown` |
| `rests_on` row | `{input, id, member?}` | `input`: the input's hash as in `built_from` (a folder member's hash is allowed); `id`: the item, catalogue entry, line (`ln-` ID) or record in that input. `member` (D8): where `input` is a folder, the hash of the member (the record) the item rests on, so that a change to that one record is visible; `input` stays the folder's hash; the checker, given the inputs, verifies that `member` is the hash of a file of that folder and, where that file is a family record or a phase document whose schema the registry lists, that it holds `id`; for any other file (a library's native store file) it verifies only that the folder holds a file with that hash, and says so in ONE note for the document, not one for each item (5.2, H4) |
| assumption | `{id, text, stands_for}` | `stands_for`: what the assumption stands in for |
| gap | `{id, text, closes, for, question?, items?}` | `for`: `person`, `hub`, or a module token of the registry (not an alias). `question`: the `id` of an unanswered question in `asked` that this gap is about. `items` (revision 5, E5): the IDs the gap is about, a list of plain tokens, none twice, at least one: nine measures with no value are ONE gap that lists them, not nine gaps with one sentence |
| `for_a_person` row | `{kind, id, text, items?, from?}` | `items`: only on a `gap` row, exactly the list of the gap it is for (revision 5, E5). `kind`: `gap` (`id` is a gap's ID), `proposal` (`id` is the ID of a `proposed` row whose `item` is null: a new item to take or leave), `decision` (`id` is the ID of a `proposed` row whose `item` is not null, or the ID of a `read` row whose effect is `stale`), `attention` (5.2, H1: `id` is the ID of a lesson item that asks only for attention, `from` the token of the module that sent it, `text` the item's text; it is read, never decided: it is printed under `### For your attention` at the end of section 2, `<from> <ID>: <text>`, one line each, and not in the table) |
| `changes` row | `{item, change, cause, also?}` | `item`: an item's ID. `change`: `added`, `changed` or `retired`. `cause`: the one cause of the change. `also`: a list of further causes of the same shape (C3), present only with at least one; both checkers verify every cause in it as they verify `cause` |
| `proposed` row | `{id, item, change, text, cause, also?}` | `id`: see 17.5. `item`: the ID of the existing item the change is to, or null for a proposed new item. `change`: as in `changes`; a new item is `added`. `text`: the proposal in one line. `cause` and `also`: as in `changes` |
| cause | `{kind, input?, id?, name?}` | `kind`: `upstream-item`, `decision`, `lesson`, `proposal`, `owner-line`, `answer`, `outcome`, `issue`, `ledger-row`, `record`, `argument`. A cause of kind `argument` (C15) is exactly `{kind: "argument", name: "<argument name>"}`: a change that an argument alone caused, naming an argument that is in `arguments`; it has no `input` and no `id`. For every other kind `input` is needed: the hash of the input that holds the cause (a folder member's hash is allowed); for `outcome`, `issue`, `ledger-row` and `record` the hash of the handed-in record, or of the folder member. `id`: what it names in that input: the upstream item's ID, the decision's or proposal's `id`, the lesson's ID, the line's `ln-` ID, the asked question's ID for an `answer`; for `outcome`, `issue`, `ledger-row` and `record`: the record's own `id` where it has one (an outcome and an issue may carry one: 17.9), for a `ledger-row` the citable ID of the row (17.4), else it is omitted. Present for every kind but `answer`, `outcome`, `issue` and `record` (and required for a `ledger-row`). `name`: the input's name, so that no hash is printed in the text |
| `read` row | `{kind, input, id, effect, from?, text?, under?}` | `kind`: `decision` or `lesson`. `input`: the hash of the record, or, for a lesson that is an item of a handed-in document (revision 5, E1), the document's data hash. `id`: its ID (the item's ID for such a lesson). `effect`: `applied`, `nothing-to-change`, `stale` or `counts-for-nothing`; for a row of kind `lesson` also `proposed` (the module made, or still holds, a `proposed` row from it), `rejected` (a person's reject removed that row, or had) and `none-for-this-module` (one row for a LEARN document that holds nothing for this module; its `id` is the document's name). A row of kind `decision` never has `proposed`, `rejected`, `none-for-this-module` or `noted`. `noted` (5.2, H1): a lesson item that asks only for attention (`asks: attention`, or `for` with no `asks`) is read once with the effect `noted`; the row then carries `from` (the token of the library of the document that holds the item) and `text` (the item's text), and only such a row has them. `under` (revision 6): on a row of kind `decision` whose decision COUNTS because it was made under an entry of a list of authorized actions (its maker is not a person), `{entry, level}`: the entry's ID and the level word in force; no other row has it, and a person's decision has none. A decision that does not count under the rule of 17.4 (a) is `counts-for-nothing`, and its `unused` row says why (the reason `records.counts` gave) |
| `unused` row | `{name, why, fault, role?, count?, names?}` | `name`: the input's name (for a folder member, its path relative to the folder, with `/`: revision 5, E4). `why`: one line. `fault`: true or false (17.2). `role`: `earlier` where it applies. `count` and `names` (revision 5, E5), together or not at all: ONE row for several inputs set aside for the same reason; `name` then says what they are, `names` holds the first five of their names (all of them when there are fewer), `count` the total. Every one of the inputs is listed under `unused`, by this row or by a row of its own, with the `fault` it has |
| `asked` row | `{id, module, question}` | `module`: a module token |
| `answers` row | `{asked, input}` | `asked`: the `id` of the question. `input`: the hash of what came back |
| `suggested_timing` row | `{text, label}` | `label` is always `suggestion` |

**section 2 is derived.** `for_a_person` holds exactly: one `gap` row for each gap whose `for` is `person`, whose `text` holds the gap's `text` and what would close it (`closes`) and which carries the gap's `items` where it has them; one row for each `proposed`
row (`proposal` when its `item` is null, `decision` when not); one `decision` row for each `read` row whose effect is `stale`, whose
`text` is exactly `a decision no longer matches what it was made about`. One `attention` row for each `read` row of kind `lesson` whose effect is `noted`, with its `from` and `text`. No other rows, none twice. Each row's `text` is shown in section 2; the `attention` rows are the lines under `### For your attention`, after the table, and the heading is printed exactly when there is such a row.

**an item's hash and what it rests on.** The item's `sha256` is the SHA-256 of the canonical JSON of exactly these eleven keys (and `concerns` and `under`, each only where the item has it, as the sorted list: C12, C13; and `for`, only where the item has it, as the module token: D7; and `asks`, only where the item has it, as its word: 5.2, H1), with
`rests_on` the sorted list of the IDs only (no input hashes), `recommended` `false` when it is absent, `legend` `false` when it is absent,
and any other absent key `null` (`shown` is the list as given, in order; `measure` the object as given):

    {"id", "kind", "text", "detail", "group", "rests_on", "recommended", "because", "legend", "shown", "measure"}

It does NOT cover `state`: a retirement is a `changes` row, not a content change; and it does not cover `carried`, `beside` or `lane`. It does not cover the
input hashes: otherwise a new upstream document would change every downstream item, and carry-forward would fail. A worked example. The
item `NOTE-002`, kind `note`, text `Ask the owner of the source list to confirm it.`, state `current`, recommended with reason `the list
has two owners`, resting on the lines `ln-9c1e04a7b3d2` and `ln-1a2b3c4d5e6f` of some inputs, no legend, no `shown`, no `measure`, has the
preimage (one line, keys sorted)

    {"because":"the list has two owners","detail":null,"group":null,"id":"NOTE-002","kind":"note","legend":false,"measure":null,"recommended":true,"rests_on":["ln-1a2b3c4d5e6f","ln-9c1e04a7b3d2"],"shown":null,"text":"Ask the owner of the source list to confirm it."}

and its `sha256` is `8c43f46cfd8b139b7f098b82b6aeda04848f26f90eb42db6b1ccf10f34be8c17`; the same item with state `retired` has the same hash. The same item as a legend item (`legend: true`) with
`shown` `[{"label":"For","text":"plans"}]` has the preimage

    {"because":"the list has two owners","detail":null,"group":null,"id":"NOTE-002","kind":"note","legend":true,"measure":null,"recommended":true,"rests_on":["ln-1a2b3c4d5e6f","ln-9c1e04a7b3d2"],"shown":[{"label":"For","text":"plans"}],"text":"Ask the owner of the source list to confirm it."}

and its `sha256` is `1540be59b9ac3a46dc4e7821916d19dce7229a94c31b7cfbdcf07d411bedbff4`.

**an item's state is one of three words,** the same in every module: `current`, `proposed` (suggested by a
model, or awaiting a decision; shown, never relied on: no item that is not itself proposed rests on a proposed item of an input), `retired`.
A library may add a `detail` word of its own beside it. What was DONE about an item is never part of the item: that lives in outcomes (17.9).

**`beside`: what was handed in about an item, without editing the item (C1).** An item may carry `beside`, a list of `beside` rows (Rows,
above). It is NOT in the item's hash preimage (the eleven keys above are unchanged), and a change in `beside` alone is NOT a `changes`
row: what was done about an item never changes the item. Handing in an outcome therefore changes `beside` and no hash of the item it names; that
item's `sha256` and `state` are the same before and after, and it has no `changes` row for it (D5: an outcome may cause a change to another item, 17.5). `beside` is present only with at least one row. A `beside` row of an
item carried forward from `revised_from` that names an input no longer handed in is kept as it was (like `rests_on`, 17.12.15). The checker,
given the inputs, verifies that each row's `input` is the hash of an input (a folder member's hash is allowed) and that the input holds
its `id` where the row has one.

**groups.** An item may carry `group`: the `id` of another item of the same document, or a short heading text (one line, at most 160
characters; 4.1, A3). A `group` that is the ID of an item of the document is that item; any other value is a heading, printed whole. A group is never an item's
own ID and never a cycle. The text renders an item under its group: an item grouped under another item is printed directly under it, and
items that share a heading are printed together under that heading. An item with no `group` is printed with the other items with no
heading, in the order of `items`. An item and the item it is grouped under are both legend items or both not (17.3, A1). Section 3 is laid out
by the rules of 17.3 ("Grouping").

**a view (A8).** A module may print a view of its document for one reader (LEARN's `--for TOKEN`). A view is a phase document that carries
`view_of`, the data hash of the full document it narrows, and `view_for`, one line saying for whom. A view is not a case document: it is
never written with `--out` (a call that asks for one is exit 2), is never `revised_from`, and a module handed a view reads it for what it
holds and names `view_of` in the `built_from` row of that input. A view holds fewer items than the document it views and keeps `revised_from`
as it was; the checker accepts that, and checks nothing about `changes` in it (no comparison with the earlier document, no item dropped), and
does not ask that an outcome handed in be listed under `unused` or be named by a `beside` row (the row may be on an item the view left out).
A module that prints views says so in `describe --json`, `phase.view`: `{"option": "--for", "values": [...]}`.

**An item's ID** has the library's own shape, declared in `describe` and in the registry: a plain token (17.12.2). It stays the same across
cycles and is never reused.

## 17.4 What may be handed in

| Kind | How it is recognised | How it is used |
|---|---|---|
| a phase document | a Markdown file whose last labelled fenced block is `json phase-document/1` and whose data is whole | its items, gaps, assumptions, questions and answers |
| a family record | a file with the suffix `.json` or `.toml` with a `schema` the registry lists | as that record: an outcome, an issue, a proposal, a decision, a library's own record |
| a folder | a folder of any kind, a library's record folder or its own native store | every regular file under it: its whole tree (revision 5, E4; 5.1) |
| a catalogue snapshot | `library-catalogue/1` | what exists in another library: to ground items and check references. A snapshot whose `content_sha256` is wrong is a fault (unchanged); one with NO `content_sha256` is read, with a note `the catalogue carries no hash of its own`, and is not a fault (5.2, H5) |
| an answer from a sibling | `library-answer/1`: what a sibling printed for a question in `asked` | recorded in `answers` |
| the owner's own text | any other text or Markdown file | as numbered source lines: see below |
| anything else | not text, too large, unreadable; a `.json` or `.toml` with no or an unlisted `schema` or that cannot be read or cannot be encoded as UTF-8 (a lone surrogate); a document whose data was changed by hand | listed under `unused` with the reason and `fault: true`; kind `unusable` in `built_from` when it has a hash |

**what an input is hashed as** (the `sha256` of its `built_from` row, and what a `rests_on` or a cause names):

- a phase document: its data hash;
- a record, a catalogue snapshot or an answer: the SHA-256 of its canonical JSON (so spacing and key order are free, and a TOML record has
  a JSON reading: a float is read as its text and a date or time as its ISO text);
- the owner's text, and an unusable input that could be read: the SHA-256 of its bytes. An input that cannot be read or is too large has
  no hash, no `built_from` row, and an `unused` row;
- a folder (revision 5, E4, corrected by 5.1: a folder is its WHOLE TREE): EVERY REGULAR FILE under it, to depth 4 (a file directly in the folder is at
  depth 1), at most 1000 files, links not followed (a link is neither read nor entered); files a version-control or editor tool leaves (a name that starts
  with `.`, and a `__pycache__` folder) are skipped and not counted. Each file is named by its path relative to the folder, with `/` between the parts
  (`chain/tasks.toml`). A file's hash is its canonical-JSON hash where it parses as a family record or a phase document by the rules above (a JSON or TOML
  file whose `schema` the registry lists; a document: its data hash), otherwise the SHA-256 of its bytes. The folder's hash is the SHA-256 of the canonical
  JSON of the sorted list of `[relative name, file hash]`; `members` counts all the files. A file that is not a family record is NOT a fault and gives no
  `unused` row by itself: the module that was handed the folder says what it used. Only a file the reader could not read at all (too large, unreadable) and
  a cut at a limit (a file beyond the 1000th, or deeper than depth 4) are faults. A library's own native store (Strat2Task's strategy folder) is read so. A cause or a `rests_on` row may name the hash of any file of the folder instead of the folder's (`rests_on.member`, D8). The `name` of an `unused` row for a member is its relative path; the `name` an item carries elsewhere (`revised_from`, `supersedes`, `incorporates`, a cause) for a document that is a member is the file's own name.

**the IDs an input holds** (what a `rests_on` row or a cause may name): a phase document, its items' IDs; the owner's text, its lines' `ln-`
IDs; a catalogue, its items' IDs; a record, its `id` where it has one (a `phase-issue/1` also has the lesson ID of 17.12.9); a record of a schema whose **citable lists** the
registry names (C2: `citable = [{schema, list, id}]`, so that `eval-ledger/1` lists `row` and `objective`, each with the key `row`), the
citable ID of each row of each of those lists: the row's ID key, and `<row>#<key>` when the row has a `key` (a correction reuses a `row` ID
with a new `key` and `replaces`; the first row, with no `key`, is cited by its `row`); a folder, those of its members. A cause of kind
`ledger-row`, a `rests_on` row and a `beside` row (17.3) may name any of these. A record that has no `id` may still be a cause by its hash
alone (17.5).

The canonical JSON is the one of the family contract part 9: keys sorted, the separators `,` and `:`, UTF-8 with non-ASCII characters as
they are, no floating-point number, no NaN. Inputs are put in a fixed order (by name, then hash, then kind); the same input handed in twice
is one input.

**Size limits by kind (D4).** A file is read up to the limit of its kind and not further; a larger one is `unusable` (17.12.4):

| Kind | Most it may hold |
|---|---|
| a `catalogue` (`library-catalogue/1`) | 16 MiB (16,777,216 bytes); the real catalogues in this family are 300 to 400 KB |
| a phase document | 4 MiB (4,194,304 bytes) |
| any other record (`.json` or `.toml`) | 200,000 bytes |
| the owner's text | 1 MiB (1,048,576 bytes) |

A file with the suffix `.json` or `.toml` is read up to 16 MiB to find its schema; only a catalogue may be larger than 200,000 bytes. Any other
file is read up to 4 MiB; a file that is not a phase document and holds more than 1 MiB is not text. A file larger than the most any kind
allows for its suffix has no hash and no `built_from` row; one read and then refused for its size has its hash and the kind `unusable`. The
library holds these numbers in one table (`phasedoc.SIZE_LIMITS`) and the independent checker in its own copy (`hublib.lint.SIZE_LIMITS`);
a test holds the two equal.

**Free text is the degraded path.** A module is code: it matches, links, orders and derives. It does not understand
prose. A line of the owner's text becomes an item only through a proposal a person has taken. Lines nobody turned
into anything are a gap, in one row, with the count.

**the source line.** A source line is a line of the owner's text, blank lines left out. Its ID is `ln-` and the first 12 hex digits of
the SHA-256 of its folded text (17.12.11), so an edit elsewhere in the file moves nothing. An item made from a line rests on
`{input: the file's hash, id: the line's ID}`. An owner-derived item's ID comes from the taken proposal's `becomes.id`; else the item that
already rests on that line; else the next free number of the library's shape (one more than the highest number ever used for that shape
in `revised_from`, never a reused one).

**the proposal record, `phase-proposal/1`.** What the hub's agent or a person writes to turn text into items.

| Key | Meaning |
|---|---|
| `id` | required: a plain token the writer chooses, unique among the proposals and decisions handed in. A duplicate is reported under `unused` and neither record is used. An `id` that is empty or not a plain token is reported under `unused` with `fault: true` and the record is not used (C10), whatever module it is for |
| `source` | `{file, text, sha256?, line?}`: the file's name and the line's own text (the file's hash and the line number are hints: an edit elsewhere in the file must not orphan the proposal) |
| `becomes` | `{library, kind, text, id?}`: the item it would become, in the library's schema |
| `by` | the principal who proposed it: `person:`, `model:` or `persona:` and a name |
| `taken_by` | the person who took it, or null or absent. Only a `person:` counts. Until then the item is `proposed` |

**the decision record, `phase-decision/1`**, until part 19 defines the hub's authenticated one.

| Key | Meaning |
|---|---|
| `id` | required: a plain token the writer chooses, unique as for a proposal; empty or not a plain token, it is reported and the record is not used (C10) |
| `about` | `{library, item, item_sha256, proposal?}`: the item decided (its ID and its `sha256`: the item's own, in the document that holds it, 17.9) and, where there is one, `proposal`: the ID of the `proposed` row it accepts or rejects. For a decision about a lesson (below) `library` is the lesson's library, `item` the lesson item's ID and `item_sha256` that item's hash |
| `decision` | `accept` or `reject` |
| `reason` | one line; required for reject |
| `by`, `made_at` | a principal, and when. A person's decision counts. Another's counts only under a list of authorized actions (17.4, `counts`; revision 6); otherwise it is `read` with effect `counts-for-nothing` and listed under `unused` with `fault: false` and the reason |
| `origin` | optional (revision 6): `directed`, `recommended-approved`, `recommended-modified`, `recommended-rejected` or `delegated`. Absent reads as `not stated`. What it says is a claim; it changes nothing the rule decides |
| `as_role` | optional (revision 6): the role the maker claims to hold, a plain token; a stated claim, not checked here |
| `under` | `{actions, actions_sha256, entry, level}` (revision 6): the list's ID and hash, the entry's ID, the level word the maker says was in force; required on a decision whose maker is not a person (a decision without it is whole, and counts for nothing) |

It names the item, not the document it was read in, so it still applies in a later cycle. **It applies only while it still matches what it
was made about:** while `item_sha256` is the item's `sha256` (for a proposed new item, while the `proposed` row whose ID is `proposal` is
still there). Otherwise it is `read` with effect `stale` and waits under "Needs a person" as `a decision no longer matches what it was
made about`. Decisions are applied in the order of their `made_at` (ties by hash). Accept makes a proposed item `current` and applies an
accepted proposed change that the library knows how to apply (otherwise `nothing-to-change`); reject retires an item, or removes a
proposed row. An accept for a retired item is `stale`: a retired item never returns.

**A lesson reaches the module it is for (revision 5, E1).** The heart of the loop: what one module learned must arrive where it can be used.

- **(a) It is read whatever its state.** An item of a handed-in phase document of another module that carries `for` = this module's token (or an alias)
  is READ by this module, whatever its state in that document: `proposed` or `current`; a `retired` one is read as withdrawn (nothing is proposed
  from it). In LEARN's own document a proposal is `proposed` because nobody has taken it; that says nothing about whether the receiving module
  should read it.
- **(b) It becomes the module's own `proposed` row.** The receiving module turns each such item into its own `proposed` row (a new item in state
  `proposed`, or a proposed change to one of its items) whose cause is `{kind: "lesson", input: <that document's data hash>, id: <the item's ID>}`;
  it applies nothing by itself.
- **(c) A decision about a lesson applies in the module the lesson is for.** A `phase-decision/1` whose `about` names the upstream lesson item
  (`library` = the lesson's library, `item` = the lesson item's ID, `item_sha256` = that item's hash) is, for the receiving module, a decision on
  its own `proposed` row caused by that lesson. Accept applies the change the row proposes, as far as the module knows how (the row goes, the item
  changes, and the `changes` row's cause is the decision, with the lesson as a further cause in `also`); otherwise the row stays waiting and its
  text says `accepted, and this module does not know how to apply it: a person edits the input`, and the decision is `read` with
  `nothing-to-change`. Reject removes the row, and it is not proposed again while the lesson's hash is unchanged. A decision that names the
  receiving module's own proposed row directly works as before. A decision whose `item_sha256` is no longer the lesson item's hash is `stale`.
- **(d) A person counts; another maker counts only under a list (revision 6).** A person's decision always counts. A `model:` or `persona:` decision
  about a lesson counts only by the rule of the next paragraph; where it does not, it is `read` with the effect `counts-for-nothing` and listed under
  `unused` with `fault: false` and the reason `records.counts` gave (with no list handed in: `no list of authorized actions was handed in`); the proposed row stays.
- **(e) Every lesson is accounted for.** Every module lists in `read` what it did with EACH lesson addressed to it (a row of kind `lesson`, the
  document's data hash as `input`, the item's ID as `id`; effect `proposed`, `applied`, `rejected`, `nothing-to-change`, `stale` or
  `counts-for-nothing`). When a LEARN document was handed in that holds NO item for this module, ONE `read` row says so (`kind: "lesson"`,
  `input`: the document's data hash, `id`: the document's name, effect `none-for-this-module`).
  The kit rules are `a-lesson-for-this-module-is-proposed-and-a-persons-accept-applies-it` and `a-models-decision-about-a-lesson-counts-for-nothing`
  (and, since 5.2, `an-item-for-attention-is-not-a-decision`).
- **(f) An item addressed to a module asks for a change or for attention (5.2, H1).** An item with `for` may carry `asks`: `change` or `attention`. Only an
  item with `asks: "change"` is turned into the receiving module's own `proposed` row (b) and waits for a decision (c). An item with `asks: "attention"`
  is READ and listed once in `read` with the effect `noted` (the row carries `from`, the sending library's token, and `text`); nothing is proposed from it
  and no decision is asked of it; the reader sees it in ONE place, the list `### For your attention` at the end of "Needs a person" (17.3 Rows), one
  line each: the sending module, the item's ID and its text. An item with `for` and no `asks` is read as `attention` (the cautious reading: nothing is put
  up for a decision that was not marked as a change), and ONE assumption of the module says so (its `stands_for` is `an item that is for this module and does
  not say what it asks`). A decision about an item that asks for attention is `read` with `nothing-to-change`. A `proposed` row or a `changes` row whose cause
  is such a lesson is a problem in both checkers. LEARN writes `asks: change` on its proposals and `asks: attention` on its leads and looks.
- **(g) The module that writes the lessons (5.2, H2).** The kit's lesson rules hand the module a document of library `learn`. For the module whose own token (or
  alias) is that library the document is its own: the three rules (`a-lesson-for-this-module-...`, `a-models-decision-...`,
  `an-item-for-attention-is-not-a-decision`) are reported `not run: this module writes the lessons` and do not fail. A module whose `describe` says
  `phase.lessons: "none"` (no item kind of its own can be changed by a lesson: EVAL) is asked only that a lesson is READ and listed (`noted`, or `proposed`
  and then waiting), not that an accept applies something.

**the principal.** `person:`, `model:` or `persona:`, then a name of 1 to 99 characters: a letter or digit first, then letters, digits,
space and `. _ @ -`. A bare name is not a principal.

**A module's own earlier document** is `revised_from`: the newest of its documents among the inputs by `made_at` (ties: the larger data
hash; a document with no `made_at` is oldest). Its token and its aliases are the same module, and a document in a folder counts. Older
ones are `unused` with `role: earlier` and `fault: false`, and may be read to find what an outcome was written against. A document handed
in whose data was changed by hand is not a document: it is `unusable`. One whose text was changed by hand is used and is `unused` with
`fault: true`. A view (17.3) is never an earlier document: it is read, and is neither `revised_from` nor listed `earlier`.

**Not handed in is not taken back.** An item is retired only when the input it rested on was handed in again and no longer holds it, or a
decision retires it, or a record of the kinds of 17.5 (an outcome, an issue, a ledger row, a record) that settles it is among the inputs. An input simply left out this time changes nothing; the item is kept and section 5 says it could not be re-checked.
"Handed in again" means an input with the same `name` as the one the earlier document's `built_from` lists for the hash the item rested on.
A renamed file is a new input: the old name is not handed in, and nothing is retired because of it.

### Delegated decisions (revision 6)

HUB is handed two records and computes neither: **`hub-actions/1`**, a list of authorized actions issued by a person (`id`, `issued_by`, `made_at`,
`levels` lowest first, `[[action]]` entries and `[[restraint]]` entries), and **`hub-level/1`** (`id`, `level`, `set_by`, `made_at`, `reason?`). Both are
inputs of any phase (kinds the registry lists; never `unused`), named in `built_from`, hashed like any record. A list's entry has `id`, `what`,
`decision` (`accept`, `reject`, `either`), `library` (`*` is any), `about_kind?`, `change?`, `role` (`*` is any), `from_level`, `tell` (`after` or `now`)
and `checked_by` (a check, or `nothing`; always shown, and no document calls an entry enforced on the strength of its wording). A restraint has `id`,
`what`, `library`, `about_kind?`, `change?`, `checked_by` and either `never = true` or `only_within` words; `never` overrides every action, and
`only_within` is read as a restraint that applies (ask first) and is shown as advisory, checked by nothing. Unknown keys are kept and noted; an entry
with a `decision`, `tell` or level word it does not know is not usable and never allows anything.

**The rule, in the spine (`records.counts(decision, about_item, inputs)`, returning yes or no, the reason and the entry or none), used by every module
and by both checkers.** In order: (1) `by` is a person: yes, `a person decided`; (2) no `hub-actions/1` among the inputs: no, `no list of authorized
actions was handed in`; (3) no `under`, or `under.actions` and `under.actions_sha256` name no list handed in: no; (4) the list's `issued_by` is not a
person: no; (5) a restraint matches (library, `about_kind`, `change`, where given): no, naming it (an `only_within` one: `a restraint applies that only a
person can read`); (6) `under.entry` names no usable entry, or the entry does not match the `decision` word, the `library` (the decision's
`about.library`, or the receiving module for a lesson), the `about_kind` (the kind of the module's own item the row concerns), the `change` (the
lesson's `Change` row) or the `role` (`as_role`, or `*`): no, naming what did not match; (7) the level in force is below the entry's `from_level` in
the list's order: no; (8) `under.level` differs from the level in force: no, `the decision names a level that was not in force`; (9) otherwise yes,
`allowed by <entry> at level <word>`. The level in force is the newest `hub-level/1` handed in whose `made_at` is not later than the decision's; none, or a
word the list does not hold: the lowest word of the list (the second with a note). The old one-argument call answers as steps 1 and 2.

A decision that counts under an entry is applied exactly as a person's would be. The module cites the decision as the cause of the change; the change
row's `also` holds `{kind: "record", input: <the list's hash>, id: <the entry's ID>}` and the `read` row carries `under`. Both checkers reject a document
that counts a decision the rule refuses, that reads one the rule accepts as counting for nothing, or that leaves `under` or the list out of the rows.
`describe --json` says `phase.decisions: "delegable"`.

**Rows that concern the same item (revision 6).** When two or more of a module's own rows that came from lessons or proposals (waiting, or applied in
this document) concern the same item of its document, each carries a `beside` row `Also about this item` naming the others (ID and text), and the
document holds ONE gap for a person for each item the rows concern, `these concern <ID> and may not all be wanted` (`<ID>` the item they concern, as P1 finds it; for an item that is not
in the document, the `<token>:<ID>` the lessons name), whose `closes` is `decide which of them is wanted; deciding one does not decide the other`, with
`items`. The module does not choose between them; deciding one does not decide the other.

**Patch 1 of revision 6 (P1 to P9, `docs/revision-6.md` section 10).** (P1) The item a decision about a lesson concerns is the EXISTING item the lesson names: (1) each entry `<receiving token>:<ID>` of the lesson's `concerns` that names an item of the receiver's document (or of the earlier document it carries from); (2) failing that, the item of the receiver's row the lesson became (the `changes` row the decision caused, or the `proposed` row). Where a lesson names several, an entry allows the decision only if EVERY one fits (a restraint applies if ANY does); where none is found, an entry that gives an `about_kind` does not fit, and the reason says the item could not be told. `counts` takes the kinds as `about_item.kinds`, a list (`kind` still works for one). The same reading serves the same-item rule. (P2) A lesson about an existing item of the module it is for names it in `concerns` as `<token>:<ID>`; naming it only in a `beside` row is not enough. (P3) The `Also about this item` rows are `{label, id, text}` and name rows of this document; they and the gap are made afresh for every document, never carried; the gap's `items` are the row IDs. (P4) The rows beside each other are those that came from lessons or proposals and are waiting, or were applied, in THIS document; a row applied in an earlier document and only carried is not named (it is an item like any other); an `Also about this item` ID is accepted only where it is a `proposed` row or the item a `changes` row is about. Known limit: a lesson accepted in one cycle and a proposal about the same item in a later cycle are not named beside each other. The rows sit on the concerned item, where it is an item of the document, naming every such row (the kit holds this); a module may also put them on each row, naming the others. The gap is raised only while at least one still waits. (P5) A decision that does not count carries, in `unused`, `counts for nothing: ` and the reason `counts` gave, word for word, with a list handed in or without one; both checkers compare. (P6) A decision that is not well formed (`records.problems` finds a fault) is not asked of `counts`: it is under `unused` with `fault: true` and has no `read` row; both checkers accept exactly that. (P7) A decision whose lesson is not handed in is read as before revision 6: `counts` is asked only when the lesson is there. (P8) The kit also fails a module that leaves a list or a level record under `unused`; its same-item rule hands in two lessons that become NEW items and name an existing one in `concerns`, and then a later document that must hold no row carried from the earlier one; its delegation rules say `not run: <why>` for a module with `phase.lessons: "none"`; its below-the-level rule also hands in a decision that is not well formed. (P9) The plain `hub decision new` form offers the `origin` and `as_role` words in its comments.

**Patch 2 of revision 6 (Q1, Q2, `docs/revision-6.md` section 11).** (Q1) Before 17.8 scans the text for clock times, paths and names, both checkers set aside the strings they must not judge (handed-in `beside` texts, carried rows, names); every occurrence of the document's own `made_at` (either spelling) is kept whole: the text is cut at each occurrence, the set-aside strings are blanked in the pieces only, and the pieces are joined with `made_at` again. A short or bare number in a `beside` text is then legal; nothing else about what is set aside changes. (Q2) The same-item gap reads `these concern <ID> and may not all be wanted` and its `closes` is `decide which of them is wanted; deciding one does not decide the other`; `items` stays the row IDs.

## 17.5 Cycles

- **Stable IDs.** The library's design says what makes two items "the same" for each kind.
- **Items are never dropped.** An item that leaves `items` is retired instead: it stays, in state `retired`. An ID present in
  `revised_from` and absent now is a problem. State moves only `current` to `retired`, `proposed` to `current` or `retired`; a retired item
  never returns and a `current` item is never `proposed` again.
- **Carry-forward.** An item no input touches has the same `sha256` as in `revised_from`.
- **Changes are complete.** `changes` lists every item whose `sha256` or `state` differs from its item in `revised_from`, and every item that
  is new in state `current` or `retired`; and nothing else. An item whose state is `proposed` is never in `changes`. The `change` is
  `retired` when the item is now retired (and was not), `added` when it is new or was `proposed` and is now `current`, else `changed`. A
  first document has `revised_from: null` and `changes: []`. A test compares the two documents.
- **Proposed.** An item new in state `proposed` (a model suggested it, or a proposal nobody took) is NOT in `changes`. It is in `items` in
  state `proposed`, and a `proposed` row says so: the row has `item: null`, `change: added`, and its `id` is the new item's ID. When a person
  takes it, it becomes `current` and is a `changes` row `added`. A proposed change to an existing item leaves that item untouched and is only
  a `proposed` row, whose `id` is a plain token that no item has. A proposed row waits there, carried unchanged, until a decision removes it or
  makes it current.
- **Every change has a cause** that is among the inputs: an upstream item, a decision, a lesson, a taken proposal, a line of the owner's
  file, an answer, or (A4) a record: an `outcome`, an `issue`, a `ledger-row` (a row of a ledger such as `eval-ledger/1`) or any other
  `record`. For these four the cause's `input` is the hash of the handed-in record (or of the folder member) and its `id` is the record's
  own `id` where it has one, for a `ledger-row` the citable ID of the row (17.4), else it is omitted; a record that has no `id` is a cause by
  its hash alone. With the inputs at hand a checker verifies that the record exists, that it is of the schema the kind says (`outcome`:
  `phase-outcome/1`, `issue`: `phase-issue/1`), that a `ledger-row`'s ledger holds that row, and that the `id` is the record's own. These
  causes let a module make, change or retire an item of its own from what a record says (a lead from a ledger row); they never let an outcome
  edit the item the outcome is about. A change with no cause fails the check. A row keeps ONE `cause` and may carry `also`, a list of further causes of the same shape
  (C3); each is a cause as above and each is verified. The kind says what the `id` names (rows, above). A cause of kind
  `proposal` makes an item and only a person's taken proposal counts; `owner-line` is used only for a retirement, because the file was
  handed in again without the line; `decision` is a `person:` decision about that item, or about the lesson the item was made from (17.4, E1 of revision 5); a `lesson` never
  changes an item on its own (see below). A cause of a `proposed` row that is carried unchanged from `revised_from` may name an input that is no longer handed in.
- **A retired upstream item is a valid cause (C14).** An `upstream-item` cause may name an item that the handed-in document still holds in
  state `retired`: that is how a retirement arrives, since items are never dropped. Both checkers accept it as the cause of retiring, or of
  proposing to retire, an item that rests on it. (An upstream item that is no longer held at all is the cause of a retirement as before: the
  input was handed in again and no longer holds it.)
- **Revising, superseding and incorporating (C8).** A document may *revise* one earlier document (`revised_from`; the cycle above),
  or *supersede* one, never both, and *incorporate* any number.
  - **Supersede.** `supersedes: {name, sha256}`: this document starts fresh and replaces that earlier document of the same module (a document
    of the module among the inputs). Then `revised_from` is null, `changes` is `[]`, and `not_carried` is REQUIRED: one row `{item, text,
    why, by?}` for EVERY item that was `current` in the superseded document and that no item of this document rests on and that does not appear again under the same ID (a legend item needs none: 17.12.32; an item of this
    document rests on it by a `rests_on` row `{input: <the superseded document's hash>, id: <the old item's ID>}`); `text` is the old item's
    text, carried; `why` and `by` are as in Rows. **An item of the superseded document that appears again in this document under the SAME ID is carried (revision 5, E7)**, whether or not its hash changed, and has no row in `not_carried`; the checker enforces it. The superseded document is not listed under `unused`; every other document of the module
    among the inputs is, with `role: earlier`. An ID of the superseded document is not reused for another thing. How a module is told to
    supersede is the module's own (an option, a decision); it says so in `describe` `phase.supersede` (`{"option": "--..."}`, taking no
    value) and the kit then tries it. The text says so in its second line (`Module ... Made .... Supersedes <name>.`) and prints, in "What
    changed", `This starts fresh: ...`, then a sub-heading `### Not carried from <name>` and a table (Item, What it was, Why: the word, then
    ` (by <by>)` where there is one), or, when nothing was left out, one line `Everything that was current there is carried.`; section 8
    prints `Supersedes <name>, data hash <hash>.`. The checker, given the superseded document among the inputs, verifies that `not_carried` is
    exactly those items, each with the old text.
  - **Incorporate.** `incorporates`: a list of `{name, sha256}`, earlier documents (of this module or a sibling plan) whose items were taken
    in. Each item taken in rests on `{input: <that document's hash>, id}` and carries a `shown` row labelled `From` whose text is that
    document's `name` (the item is a `carried` row: its text was copied). A document that is revised or superseded is not also incorporated.
    Each row is a document handed in, or the same row of `revised_from`; some item rests on it; section 8 prints
    `Incorporates <name>, data hash <hash>.` A document may incorporate a plan that is NEWER or OLDER than `revised_from` (D10): an incorporated
    document is never `revised_from` (the newest document of the module among the inputs that this document does not incorporate is), it is listed in
    `built_from` as an input, and it is not `unused`. **What was not taken in (D10).** `not_taken_in` is REQUIRED (possibly `[]`) exactly when
    `incorporates` is not empty: one row `{from, item, text, why}` for EVERY item that is `current` in an incorporated document and that no
    item of this document rests on (a legend item needs none, as in 17.12.32); `from` is that document's data hash, `text` the old item's text,
    carried, `why` as in Rows. "What changed" prints, for each incorporated document, a sub-heading line `### Not taken in from <name>` and a table (Item, What
    it was, Why), or, when everything was taken in, one line `Everything that was current there is taken in.` The checker, given the
    incorporated document among the inputs, verifies that `not_taken_in` is exactly that document's current items that nothing new rests on, each
    with the old text.
- **what is applied and what is only proposed.** Applied: what the inputs settle by themselves: an upstream item changed or was
  retired; a person took a proposal; a decision was made. Proposed only: anything that is a judgement, such as a lesson suggesting an
  objective be dropped. It waits in `proposed` for a decision; a lesson as the cause of a change needs a `person:` decision among the inputs.
- **An outcome never changes the item it names; it may cause a change to another (D5).** Handing in an outcome for item X leaves X's hash and
  X's state as they were and gives X no `changes` row. The outcome MAY be the cause (kind `outcome`) of a change to a DIFFERENT item of the module's
  own: for example a step that a cap had deferred becomes planned because a done step freed a slot. Outcomes go to EVAL. A module that wants a
  reader to see what was handed in about an item puts it in the item's `beside` (17.3, C1), which is not in the hash, and may list the item under
  a `lane` (17.3, D6), which is not in the hash either. The kit's rules `outcome-never-edits-an-item` and `beside-does-not-edit-an-item` check only
  the item the outcome names.
- **what a decision or a taken proposal set stays set** in later cycles without being handed in again,
  because the item now holds it. It changes only when a later input changes it.

## 17.6 Names, cases and time

- With `--out`, the file is `<TOKEN>_<YYYYMMDDTHHMMSSZ>.md`, the token in capitals, for example `PLANS_20261208T085300Z.md`.
- A file that exists is never written over. A new cycle writes a new file; nothing is appended.
- A case is a name or number and a folder of these files. A hub may keep more beside them: the inputs, the
  outcomes and issues, its decisions, its ledger of calls.
- Replay: the same inputs, `--case`, `--made-at` and `arguments` give the same bytes (an answer that was obtained by asking is among the inputs once
  it is saved, 17.10). The module-specific arguments that changed what the
  document says are recorded in `arguments` (C15), so a replay needs them too: names without dashes (`period`, not `--period`), values as given
  (one-line texts, whole numbers, booleans, or lists of those). `--case`, `--made-at`, `--out`, `--json`, `--context` and the INPUT paths are
  NOT in it. Section 8 prints them as one line, `Arguments: name: value; name: value.` (sorted by name; a list joined by `, `; `true` or
  `false`), exactly when there are any. A change that an argument alone caused has the cause `{kind: "argument", name}` (17.3 Rows).
- Time is a fact about when something was made. A module may suggest timing. A date a person wrote is shown and,
  once past, flagged. "Once past" is judged against `made_at` only, never a clock; without `made_at` nothing is flagged and the
  document says "time not given". No state changes, nothing is blocked and nothing is refused because of a date. The one
  exception is a validity window a person set on purpose.

## 17.7 What every module says about itself

`describe --json` says, for `phase`: the input kinds it understands; its item kinds, the ID shape, and what makes
two items the same; which catalogues it draws on; which siblings it may ask (`phase.siblings`) and which it asks directly (`phase.asks`, 17.10; the kit fails a module other than PLANS that lists `path`); optionally `phase.lessons: "none"` where no item kind of its own can be changed by a lesson (5.2, H2); which of its records are reference
content and which are case work; and the input that, when complete, lets it answer with no gaps. The registry
(`hublib/data/registry.toml`) holds each module's item kinds and ID shapes.

**`acts` (revision 5, E2).** The registry gives each item kind `acts`: `true` when an operator can DO an item of that kind and write an outcome
against it (a plan `step`, a `collection`, a Strat2Task `task`, a hand-written work item), `false` otherwise (a `limit`, a `goal`, a `line`, an
`authority`, an `objective`, an `effect`, a `strategy`, a `lead`, a `look`, a `proposal`, a legend kind, EVAL's own kinds). `describe` `phase.kinds`
carries the same flag: a list of `{kind, acts}`, one row for each item kind. A module that lays out scoring makes a row only for kinds with
`acts: true`; a measure makes a measure row whatever the kind of the item that carries it. `hub registry` prints the flag, and `hub missing`
(17.9) uses it.

**The registry for `plans` and `eval` (D2).** Revision 4 drops EVAL's item kind `before`, and lists for `plans` the item kinds `step`
(`STEP-[0-9]{4,}`), `collection` (`COL-[0-9]{4,}`) and `limit` (`LIM-[0-9]{4,}`) and the schema `plans-limits/1`.

**The registry is extensible (A7).** A library's `describe --json` `phase` block is the source for its own kinds and ID shapes; HUB's
registry is the family's copy, and a test in each library holds the two equal. A library that adds a kind or a schema has HUB's registry
extended with it (a record in `registry.toml`) before it ships. A checker that is given no registry entry for a kind notes it (`NOTE`: the
kind has no ID shape in the registry, so its IDs were not shape-checked) and does not fail. **An item with `legend: true` needs no registry
entry for its kind** (C4): its IDs are shape-checked only where the registry lists a shape, and it is never noted. The registry also lists,
for a library that writes a record with rows others cite, the record's **citable lists** (C2, 17.4). A module that prints views names the option under
`phase.view` (17.3). `hub describe --json` prints `part17_revision`: the revision of this text; a library can say which revision its
vendored spine follows.

## 17.8 What the independent checker checks

The checker is `hublib/lint.py`, written from this text alone. It imports the standard library only. It reads the registry as DATA through
`--registry FILE`; without it, the shape of an ID, a module token and a record's schema are not checked, and a note says so.

From the file alone: the block is last and labelled and is the only labelled block; the data has exactly the keys and rows of 17.3; the
data hash recomputes; `text_sha256` is present (its absence is a problem) and matches the text (a mismatch is a note, and then everything the
checker finds in the text is a note too); the text opens with `# ` and the headline, the module line, and every heading of 17.3 once, in
order; every `built_from` row has a hash; every `changes` row names a cause; every item has an ID of the library's shape and one of the three
states and a hash that recomputes; every gap says what would close it; `suggested_timing` rows are labelled; section 2 is exactly what is
derived in 17.3; what the data holds is shown in the text; a proposed thing is printed under the sub-heading for proposals (below); the legend
is printed after the work (17.3); no hash appears above section 8; the file name, when it has the shape of 17.6, names the library and
`made_at`.

**the checker reads structure, never wording (A2).** No check of either checker decides from the WORDS of a text that a proposal was
applied, that an item is an outcome, that a thing is a recommendation or a suggestion, or anything else: a module's proposal, item, `shown`
or `detail` text may hold any word (`done`, `applied`, `accepted`) and no workaround is needed. What is checked instead is structure only:

- "Nothing in `proposed` is printed as applied": every `proposed` row's `id` appears in section 6 in a table row, under the sub-heading line
  `### Proposed, not applied` (printed exactly when `proposed` is not empty), and in section 2 (17.3: derived); no `changes` row names that
  `id`; and an item in state `proposed` appears in section 6 only under that sub-heading and in section 3 in a table row that holds a cell
  equal to its state, `proposed`.
- "Outcomes never appear as item state": the `state` key is one of the three words and that is all; `detail` and every text are not read for
  words.
- A recommendation is shown when its `because` is on the line under the table, `<ID>: ... Why: <because>` (17.3, D11); a suggested timing when its
  `text` is in section 8.

**what must not appear.** An absolute path. The name of the machine or the account the checker runs as. A clock time other than
`made_at`. These MAY appear: `made_at`; the family's file names; the `name` of an input (in `built_from`, `revised_from`, `unused` and a
cause); and anything in a row marked `carried: true`. A row is `carried` when its text was copied from something handed in (a line of the
owner's file, an outcome's `what`, a lesson's words); then the text is shown as given. The checker tells this from the file alone. The
definitions are in 17.12.12. A carried row's strings are also taken out of the text before it is looked at for a hash, a path or a time
(each replaced by a character that joins no token, so that what is left reads as it would not have in the text); a hash-like run or the ID of
a line is shown only in a `carried` row (17.3, `shown`).

Given the inputs as well: every `built_from` row matches an input and every input has a row; `revised_from` is the newest document of this
module among the inputs; every `rests_on` names an item its input holds, or one carried from `revised_from`; every `beside` row names an input that was handed in,
or is the same row of the same item of `revised_from`, and an `id` its input holds; every item with `beside` rows has the line of 17.3
in "What to do"; `changes` is exactly the
difference from `revised_from`; no item rests on something that was never handed in in any cycle (read: a row that no input holds must be
carried from the same item of `revised_from`); every cause is held by its input (for a cause of a record kind, 17.5: the record exists, its
schema is the kind's, a `ledger-row`'s ledger holds the row, the `id` is the record's own); a `built_from` row of a view names the `view_of`
the view holds; every input that could not be used, every earlier
document, every outcome handed to a module that is not EVAL and every decision that counts for nothing is listed under `unused` with the
right `fault`; every decision about this module is under `read` (a decision about a lesson addressed to this module too: 17.4, E1 of revision 5); every item of a
handed-in document of another module that carries `for` = this module has a `read` row, and a LEARN document with nothing for it has one
`none-for-this-module` row; `not_carried` lists no item that appears again under the same ID (E7); an `unused` row that stands for several inputs
(E5) lists the first five names, and every input set aside is listed by it or by a row of its own.

**the independent checker is the oracle of the conformance kit.** The kit (`hublib/conformance.py`) passes every document a module under
test prints through it, from the file alone and with the inputs, and compares the library's own check with it: they must agree on whether
there is a problem. The kit passes the registry it was given to every check it makes, the reading of the causes included (C4), and, where
`describe` `phase.view` lists more than two readers, checks the first and the last only (C7).

## 17.9 What the operator or agent writes back: outcomes and issues

A module cannot make anyone follow its document. It can make what happened easy to write down and to compare.

**An outcome, `phase-outcome/1`,** says what was done about one item.

| Key | Meaning |
|---|---|
| `id` | optional (C3): a plain token the writer chooses; where absent the record is cited by its hash alone, as before |
| `item` | `{library, id, sha256}`: the library, the item's `id` and the item's own `sha256`: the hash of THAT item in THAT document (revision 5, E3) |
| `document` | the data hash of the document acted on: a hint, for the record; may be left out |
| `result` | `done`, `done-differently`, `partly`, `not-done`, `not-applicable` |
| `what` | one line; required for `done-differently` and `partly` |
| `values` | rows of `{measure, value, unit?, how}`: a measure's value is written on the outcome of the act that produced it, once. `value` is a whole number or a text (a decimal is written as text) |
| `evidence` | hashes and locators only: a 64-digit hash, or a locator `name:place` (17.12.13) |
| `by`, `made_at` | who acted (a principal), and when |

**An issue, `phase-issue/1`,** is a note made on the spot when something got in the way. No analysis.

| Key | Meaning |
|---|---|
| `id` | optional (C3): as for an outcome |
| `item` | `{library, id, sha256}` as above, or null |
| `phase` | the module's token, so it can be routed when no item is named |
| `kind` | `blocked`, `missing`, `wrong`, `unclear`, `slow`, `other` |
| `what` | one line |
| `by`, `made_at` | who noted it, and when |

Both are written once; a correction is a new record naming the old one. Every library prints the two forms and
checks a filled one. A record has exactly the keys of its table; another key makes it not whole. An item with no outcome is `unknown`,
never done.

**The hash in a record about an item is the item's (revision 5, E3).** Wherever a record or a ledger row names an item of a phase document (`item`,
`item_sha256`), the hash is the `sha256` of THAT item in THAT document, never the hash of a row that some other document made about it. A ledger
row may also carry `row` and `row_sha256` for the guide row it was scored on. The registry's `citable` notes for `eval-ledger/1` say so too.

**What "done" means for planning (revision 5, E6).** An outcome `done` or `done-differently` means the work is done (the second with a difference a
reader must see: the outcome's `what`); `not-applicable` means no work is owed; `partly` and `not-done` mean work remains. A module that plans what
remains treats the first three as not to be planned again, each under its own lane (`Already done by record` for `done` and `done-differently`,
`Not applicable by record` for `not-applicable`), with the record beside the item (`beside`, 17.3).

**An outcome is written against some kinds only (revision 5, E2).** Only an item whose kind has `acts: true` (17.7) is something an outcome is
written against. `hub missing DOCUMENT [RECORD ...]` lists the `current` items of such a kind in DOCUMENT, a legend item excepted, that no
handed-in outcome names (by library and ID), one per line (the ID, two spaces, the text); exit 0 when there is none, 3 when there are some.

**The forms fill themselves in (revision 5, E9).** `<command> outcome new DOCUMENT ITEM` (and `hub outcome new`) reads the document and writes the form with
`item` (library, ID, the item's `sha256`), `document` (the document's data hash) and a ready `id` already filled: `out-` and the first 8 hex digits of
the SHA-256 of the canonical JSON of `[library, item ID, item hash]`, so that a person types only `result`, `what`, `evidence`, `by` and `made_at`.
`issue new` does the same with `iss-` (the ID of the record, not the lesson ID of 17.12.9). An item whose kind has `acts: false` gets the outcome
form with a first comment line, `this kind of item is not something an outcome is written against`.

**A notice, `phase-notice/1` (revision 6),** is what `hub case add` writes into `records/notices/` when it files a decision that counts under an entry with
`tell = "now"`: `id`, `about {library, item, item_sha256}`, `decision`, `by`, `as_role`, `under`, `made_at` (the decision's) and `text` (one line). It is a record
of the case; delivering it is not the hub's. `tell = "after"` writes nothing at once.

**who says what success looks like.** EVAL does. A phase document says what is to be done.
EVAL's guide says, for each row, what success would look like and how to score it, drawing on the measures and
targets it was handed (an item's `measure`, 17.3), and prints that text only where there is something to state (17.3, A6). The checker
does not read any text for "done looks like": what each module prints on its items is its own.

**Scoring rows, one for each piece of work (5.2, H6).** A module that lays out scoring (EVAL) makes a row for each handed-in item whose kind has
`acts: true`. When the documents handed to it include items with `acts: true` from MORE THAN ONE module (a plan and the chain it came from: a task and the
step that plans it are one piece of work), the hub says which module's items are the work to score (EVAL's `--rows-from TOKEN`, repeatable); rows come
only from the documents of those modules. Without it the module makes rows from every document and MUST say so in an assumption that names the modules
that gave rows and warns that work may be counted twice. Measures (and objectives) always come from every document. HUB has no code for this: it is the
contract's text and the walk's (`tests/loop`).

## 17.10 asking a sibling

Some modules need another to finish their job. PLANS needs PATH to say where data lives and how to reach it.

- **No phase module calls another. The one exception (D1, the owner's ruling):** PLANS may ask PATH's route planner directly, because turning goals
  into a course of action needs to know where data lives and how it is reached. The bounds, exactly: the command that runs PATH comes only from
  the hub's argument or the private overlay (`--context`), never from a document handed in; only plain type tokens (17.12.2) are passed to it; no
  shell is used; the call has a time limit and a size limit (what comes back is no larger than a record, 17.4); and what comes back is read as
  hostile data, as any input is. Any further exception needs the owner's ruling. A module's `describe` `phase.asks` lists the sibling it may ask
  (an object whose keys are module tokens, or a list of them; the value of a key is the module's own account of how the hub says where to find
  it; absent or empty when it asks nothing); the kit fails a module that lists any sibling other than PLANS listing `path`.
- A module states each question in `asked`, with an ID.
- Where the sibling is available, the module asks it directly, read-only, and records the answer in `answers` with its hash. This is one step
  for the caller.
- **An answer is an input either way, so a replay is exact (D9).** An answer a module obtained by asking is recorded EXACTLY as if it had been
  handed in: a `built_from` row of kind `answer` named `answer-<asked id>.json`, with the SHA-256 of the canonical JSON of the answer as its
  hash, and the same `answers` row and the same `beside` rows as a handed-in answer gives. With `--out DIR` the module also writes each answer it
  obtained, beside the document, as `<document name without .md>.answer-<asked id>.json` (the answer in canonical JSON, one line; a file that
  exists is never written over). Handed those files in again, with no command named, the module gives the SAME BYTES as the run that asked. An
  answer file is matched to its question by its CONTENT (the module's own rule), not by its name, and the name recorded in `built_from` is
  always `answer-<asked id>.json`, whatever the file was called. A hub that hands in an answer a sibling printed wraps it as a
  `library-answer/1` (17.12.37). The checker accepts a row of `built_from` of kind `answer` that is an input of that hash (any file name) or is
  named `answer-<asked id>.json` with a row of `answers` for that question and hash; a `beside` row may name the hash of such an answer.
- Where the sibling is not available, or an answer was handed in as an input, the module uses what it was handed. A question with no answer is a
  gap that says which sibling would close it: its `for` is the module and its `question` is the question's ID.
- A sibling is only ever asked something read-only. `describe` lists which siblings a module may ask (`phase.asks`, above), and how the hub tells
  it where to find them.
- The answer's hash is part of what the document was built from, so a replay with the same answer is the same bytes. The kit rule
  `a-saved-answer-replays-exactly` runs for a module whose `describe` lists `phase.asks`: it makes the module ask, with the words the library
  gives the kit, and with `--out`; checks that each obtained answer is saved beside the document under the name above and recorded as above;
  hands the saved files in again (under other names too) with no command named and compares the bytes.

## 17.11 Not in this part

The registry and catalogue snapshots (part 18). What a reference may point at (part 18). The hub's authenticated
decision record (part 19). The executor's run record (part 20).

## 17.12 Clarifications

Each of these settles a place where the first text was silent or said two things. Where one is also a ruling of the designer, the number
of the ruling is given (docs/decisions.md).

1. **A text is one line.** Every string in the data (other than a hash) is one line of at most 400 characters: NFKC-normalized, no format,
   control or surrogate character, runs of white space folded to one space, none at either end. A module cuts a longer text and says so
   under `unused` with `fault: true`. The headline is one line. A text that is required is not empty.
2. **A plain token** is a letter or digit, then up to 99 letters, digits and `. _ : @ -`. IDs of items, gaps, assumptions, questions,
   proposed rows, proposals and decisions are plain tokens; an item's ID also has the shape the registry lists for its kind (a kind the
   registry does not list is not shape-checked, and the checker notes it: A7). A module token is lower case, `[a-z][a-z0-9]{1,15}`, and is the registry's token, never an
   alias. `library` and every `for`, `module` and `phase` that names a module is that token.
3. **Every heading is printed.** Sections 2 to 9 are always printed, each under its exact heading line, in order. An empty section says so in
   one line. The data block is the canonical JSON on one line. A fence is a line that begins with three or more backticks at its first
   character; the closing fence has at least as many and nothing else. The data block is the last labelled block and the last block of
   the file, and nothing but blank lines follows it. A byte-order mark is a problem. Line ends are `\n`; a `\r` is part of the text and makes
   `text_sha256` stop matching.
4. **Bounds.** The size of a file is limited by its kind (17.4, "Size limits by kind", D4): a catalogue 16 MiB, a phase document 4 MiB, any other
   record 200,000 bytes, the owner's text 1 MiB. JSON nested at
   most 24 deep, no floating-point number, no NaN, no key twice. A folder: at most 1000 members read. A larger input is unusable, with a
   reason.
5. **Exactly the keys.** A row has the keys of its table in 17.3 and 17.9 and no other; the top level has the keys of the data table and no
   other; a record has the keys of its table. `members` is present for a folder and only for a folder. A repeated row (the same name and hash
   in `built_from`, the same `{input, id}` in `rests_on`) is a problem.
6. **Finding a record.** A record is recognised by the suffix of its file name, `.json` or `.toml`; any other text is the owner's text. A
   `.json` or `.toml` with no `schema` or one the registry does not list is unusable, not text. A JSON file whose schema is
   `phase-document/1` is unusable (a phase document is a Markdown file). A proposal is matched to a line by the file's name and the line's
   own text; the hash and the line number only break a tie. The match is `found`, `file-not-handed-in` (nothing is taken back) or
   `line-gone`.
7. **Proposed rows.** The `id` of a proposed row for a new item is that item's ID; for a change to an existing item it is a plain token that
   no item has. A proposal whose item is retired is not used (`unused`, `fault: false`). A proposal for another module is not used
   (`unused`, `fault: false`). An issue or lesson that suggests a change only proposes it; a rejected proposed row is not proposed again
   while the rejecting decision is handed in.
8. **Decisions in order.** Decisions are read in the order of `made_at`, ties by hash. A decision that is not whole is `unused` with
   `fault: true`. A decision about another module is `unused` with `fault: false`. A decision made by a model or a persona is `read` with
   `counts-for-nothing`. An accept or reject that changes nothing because it already holds is `nothing-to-change`.
9. **A lesson** is a record handed in that carries an `id`; its ID is that. A `phase-issue/1` has the lesson ID `iss-` and the
   first 12 hex digits of the SHA-256 of the UTF-8 text `iss:` followed by the record's hash (so that the ID is never a prefix of a hash),
   whether or not it carries an `id` (C3: that `id` is what a cause of kind `issue` and a `beside` row name; it is not a second lesson ID).
   A lesson never changes an item by itself.
10. **The name in a cause** is the name of the input, for the reader, so that no hash is printed in the text. It is never a path.
11. **Folding a line.** The folded text of a line of the owner's file is: NFKC; format characters (category Cf) removed; runs of white
    space folded to one space; control and surrogate characters removed; folded again; both ends stripped; case folded (Unicode
    `casefold`). A line's ID is `ln-` and the first 12 hex digits of the SHA-256 of the UTF-8 bytes of that.
12. **What must not appear, exactly.** A *token* is a run of characters that are not white space; the characters `( [ { < " ' \``, `,` and `;`
    that open it do not belong to it, and one that follows them does start it. An *absolute path* (A9) is a token that STARTS with `/`
    followed by a path segment (letters, digits and `. _ @ + -`) and then either another `/` or a segment that ends a file-like name (it
    holds a `.` followed by a letter or digit); or one that starts with `~/`, a drive letter, a colon and a `\` or `/`, `\\host\`, or
    `file://`. Written so: `/etc/hosts`, `/srv/data`, `/notes.txt`, `(/var/log/x)`, `~/work`, `C:\Users\x`, `D:/x`, `\\host\share` and
    `file:///x` are paths. `a/b`, `and/or`, `1/2`, `look/plans/PLN-0004`, `a/b/c`, `https://example.org/a`, `./x`, a lone `/` and a bare
    `/tmp` are not: a slash inside a key or a label is not a path, and the contract does not guess at a bare directory. A *clock time* is
    `YYYY-MM-DDThh:mm` with or without seconds and a `Z`, or `hh:mm:ss`, or the compact `YYYYMMDDThhmmssZ` that is not part of a family file
    name; a date alone and `12:30` are not. *The name of the machine or the account* is the host name and the user name of the machine and
    account the checker runs as, those of at least 4 characters that are not one of `root user admin test host localhost case demo data`,
    matched as a whole word without regard to case. The family's file names, `made_at` and its compact form are removed before looking. These
    are looked for in every string of the data and in the text (with the exempt strings of 17.8 taken out of it).
13. **Locators, principals and values.** A locator is `name:place`: a name starting with a letter, then up to 30 letters, digits and
    `+ . -`; a colon; then 1 to 200 characters with no white space, not an absolute path, and not beginning with `/`, `~` or `\`. Evidence
    holds 64-digit hashes and locators and nothing else. A decimal value is written as text. The `phase` of an issue and the `library` of
    an item, a decision or a proposal's `becomes` are module tokens of the registry. `becomes.id`, when it is there and not empty, is a plain token.
14. **Never relied on.** No item that is `current` or `retired` rests on an item that is `proposed` in an upstream document.
15. **The earlier documents.** A rest on an input that is not handed in again is allowed only as the same `{input, id}` row of the same
    item of `revised_from`. When the earlier document is not handed in, `revised_from` is null.
16. **The word of a change.** See 17.5. A cause's `id` for an `owner-line` is the line's `ln-` ID, and the line must be one the item rested
    on and the handed-in file must no longer hold.
17. **Detail.** A `detail` is one line, data for programs, never printed (A3). The checker reads its shape and not its words: no word of a
    `detail`, a `text` or a `shown` is an outcome, and no text is read for "done looks like" (A2). The outcome words of 17.9 are the values
    of an outcome's `result` and mean nothing anywhere else.
18. **Two screens** is a note, never a problem, in both checkers (R12). The legend (17.3, A1) is not counted, and the note says so.
19. **Where a hand edit lands.** When `text_sha256` does not match, a checker reports one note, and everything it finds wrong in the text is
    a note, not a problem: what it shows is the editor's. Everything it finds wrong in the data is a problem as always.
20. **The kit's oracle.** `hublib/conformance.py` judges every document with `hublib.lint` and also with `phasedoc.check`, and fails the rule
    `checkers-agree` when one finds a problem and the other does not.
21. **`--json` with `--out`** prints only the data block as one canonical line; the file is still written and its name is not printed. (A12;
    EVAL and the reference module already did it.)
22. **A reason never quotes an input.** An `unused` row's `why` says what was wrong and never holds text taken from the input: not the
    schema it named, not a line of it (A12; EVAL stripped such text by hand, because the quoted schema was hostile text that the library's
    own check then found a path or a time in). A library's own check reads the registry it is given (`phasedoc.check(path, inputs,
    registry=...)`, default the packaged one) and reads the inputs with it; no global state needs patching (A11).
23. **A text that cannot be encoded.** A JSON or TOML record that holds a lone surrogate (or any text that cannot be encoded as UTF-8) is
    `unusable` with the reason, a `fault` row, exit 3, in both checkers and in the library; it is never a traceback (A11).
24. **Carried text is exempt from the hash rule and cannot make a path (A12).** The strings of a `carried` row are exempt from the rule that
    no hash appears above section 8 (a hash in an owner's line is shown as it was written); and the text that is left once they are taken
    out never makes a token: each is replaced by a character that joins no token. A key written `look/plans/PLN-0004` is not read as a path
    (A9), and neither is what is left of it.
25. **A legend item groups with its own kind of item.** An item grouped under another item is a legend item exactly when that item is (A1,
    A10): a legend item is never printed under an actionable one.
26. **The measure of a view and the proposals sub-heading are structure.** `### Proposed, not applied` and `### How to read this` are
    heading lines of the text: exact, on a line of their own, each at most once (A1, A2).
27. **No network or process library in the spine (C9).** `hublib/phasedoc.py`, `records.py` and `inputs.py`, and anything else a library
    vendors, import no `socket`, `http`, `urllib`, `ssl`, `subprocess` or any other network or process module. The name of the machine
    that 17.12.12 forbids in a document is read from the operating system (`os.uname`), the account's from `getpass`; neither opens a
    connection. A test holds this with a syntax-tree walk over the three files.
28. **An ID that cannot be used (C10).** A proposal or a decision whose `id` is empty or is not a plain token is not whole: both checkers
    require it under `unused` with `fault: true` (17.12.8) and not under `read`, and the library does not use it. It is never one of the
    two that "hold the same ID", and a module never needs a `read` row for it, which no `read` row could hold.
29. **A record gone from a folder handed in again (C11).** An item that rested on a record of a folder, handed in again without that record,
    is not retired: 17.4 gives the owner's text a retirement and a record only the causes of 17.5, none of which says "this record is gone".
    The item is kept, a gap for `hub` says the record is gone from the folder, and only a decision retires the item. (Strat2Task's
    reading, which is the cautious one.)
30. **A decision that applies nothing (C11).** An accept of a proposed change that the module cannot apply is `read` with effect
    `nothing-to-change` and leaves the `proposed` row where it is, waiting (17.5); a person who wants it gone rejects it. A reject removes
    the row. An accept that makes a proposed item `current` removes its row (it is then a `changes` row `added`). (The reference module's
    reading; nothing is dropped silently.)

31. **An outcome handed to a module that is not EVAL (C1).** It is listed under `unused` with `fault: false`, unless the `input` of a
    `beside` row of an item is its hash: then it is used, and no `unused` row is needed (both checkers). EVAL's guide, which scores, is
    unchanged.

32. **A legend item of the superseded document needs no `not_carried` row (C8, C11).** It explains how to read, not what to do, and rests
    on nothing, so no item could ever rest on it; the superseding document prints its own legend. Every other current item of the
    superseded document is carried (something rests on it) or has a row.
33. **`concerns` and `under` are in the hash only where the item has them (C12, C13).** Keeping the eleven keys of the hash when an item
    has neither means that no item of a document of revision 2 changes its `sha256` when it is read by revision 3. A module that derives an
    item from another carries its `concerns` forward. `Concerns` is not a `shown` label: a library that showed `Concerns` there moves it
    into `concerns`.
34. **`input` of a cause (C15).** It is needed for every kind but `argument`, whose cause names an argument and no input.

35. **A text is read as bytes, never as a name (D3).** A file whose suffix is not `.json` or `.toml` and that holds no labelled phase-document
    block is the owner's text, whether or not it ends with a line feed, and whether it holds one line or many: both the library and the
    independent checker call it text. A text of one line with no final line feed is never taken for the name of a file, even when a file of that
    name exists: what is read is the bytes of the file handed in and nothing else (the library's `inputs.read_file` hands the bytes, not the text, to
    the reader of documents).

36. **A `beside` row always names an input (D13).** A row that says "nothing was handed in for this item" is not carried from any input and is no
    `beside` row: a module that wants to say so says it in the item's `text`, a `shown` row or a gap, never in `beside`. A module that has nothing
    handed in for an item prints no `beside` row and no line for it.
37. **The answer record (D13).** An input of kind `answer` is a `library-answer/1`: a JSON object with `schema`, `ok`, `library` (the sibling's
    token), `command` and `data`. What a sibling printed with no `schema` is not an answer: bare, it is `unusable` (17.4, a record with no
    schema). A hub wraps it as `{schema: "library-answer/1", ok, library, command, data: <what the sibling printed>}`; the module does the same
    for the answer it asks for directly, and hashes that wrapper. The family has no floating-point number: a number that is not whole is written as
    its text (`"0.01"`) in the wrapper before it is hashed, by the hub or by the module; a file that holds a decimal number is `unusable`.
38. **`under` and the nearest parent (D13).** `under` lists every ancestor of the SAME document an item sits under (a task under its effect and its
    objective); the nearest parent is `group` when it is the ID of an item (it is one of `under`), and a reader that needs the nearest takes it
    from `group`. Nothing orders the others.
39. **The option that supersedes (D13).** `phase.supersede` names an option that takes no value; the kit calls it bare. A module may also accept the
    option with a value (the document to replace, which is then also an input); that is the module's own addition and the bare option still means
    the newest document of the module among the inputs.

40. **A lesson that is an item of a document (revision 5, E1).** The lesson of 17.12.9 is a record with an `id`; a lesson is also an item of a
    handed-in phase document that is `for` this module (17.4). Both are read; the `read` row of the second names the document's data hash as
    `input` and the item's ID as `id`. The row `none-for-this-module` has the document's NAME as `id`: a LEARN document is addressed to no one
    in particular, and its name is the one thing a reader sees of it. The `lesson` cause of a `changes` row that a decision applied needs a `person:`
    decision (accept or reject) about the lesson item, as it needs one about the item itself for a record lesson. A withdrawn (`retired`) lesson
    proposes nothing and a row already waiting from it stays until a person rejects it.
41. **A long row that lists IDs (revision 5, E5).** The IDs of `items` are printed in the cell of the row, after the text; the reader's tool wraps
    the line, and the rule of two screens counts a long line as the lines it wraps to (17.3).
42. **Where a folder's members are named (revision 5, E4).** `built_from` names the folder; `unused` names a member by its relative path; a cause, a
    `rests_on` row and a `beside` row name a member by its hash. A document inside a folder is a document handed in: it is `revised_from`, `earlier`,
    superseded or incorporated by its own file name.
43. **A document of another case (revision 5, E10; REPORT misfit "a wrong earlier document is not flagged").** A document of this module among the
    inputs whose `case` is another case than this call's, both given, is a NOTE for both checkers unless the document holds a gap for `hub` (the
    hub's to settle: it chose the documents). It stays `revised_from` as 17.4 says; nothing is refused for it.
44. **`hub missing` and a legend item (revision 5, E9, E10).** A legend item explains how to read; it is never in the list `hub missing` makes. An
    item whose kind the registry gives no flag is not listed either: a flag is never guessed.

45. **What is left of an earlier guide (5.2, H7; EVAL's notes).** A row of an earlier document that is no longer work (a guide made before `acts` made no row
    for a limit) is KEPT by "not handed in is not taken back", and the module's gap says so; the contract has no cause for "this kind is not work", and
    none is added: a row is retired only by a cause 17.5 lists.
46. **The scored item's hash in `detail` (5.2, H7).** An item's `detail` may hold, as data for a program, the hash of the item it stands for in another
    document (EVAL's guide row holds the plan item's hash for the ledger). It is never printed and it is in the hash of the row that holds it.
47. **An item made from a lesson rests on the decision, never on the lesson (5.2, H7; PLANS's notes).** A lesson item in LEARN's document is always
    `proposed` (a person has taken nothing there), and an item that is not `proposed` may not rest on an upstream item that is only proposed (17.8). So an item
    that a person's accept applied rests on the decision (a record), and the lesson is the cause named in `also` (E1 (c)).
48. **A proposed child has no cells (5.2, H7; LEARN's notes).** A proposed child (4.1, A5) is no row, so its `shown` rows are not printed in section 3; the
    checkers do not look for them in the text. They stay in the data block, for a program. Its own words are printed on its parent's line (5.2, H3).
49. **A heading of more than 160 characters (5.2, H7; PLANS's notes).** A `group` is at most 160 characters (17.3, A3), so a module whose heading is the
    goal's words cuts it itself, with `...`; the contract gives no other way and the checkers do not read the words.
50. **An ID taken from the shape of an ID (5.2, H7; LEARN's notes).** Where the document an item belongs to was not handed in, a module may decide from the
    shape of its ID whether the item is work (`T-01` a task, `E-01` an effect). That is a guess: the module says so in an assumption, and takes a shape that
    fits no kind as work, never guessed away.

## 17.13 The rulings of 2026-12-08, where they sit

R1 named row shapes: 17.3 Rows. R2 `text_sha256`: 17.3. R3 the item hash: 17.3. R4 items, changes, proposed: 17.5. R5 input hashes: 17.4.
R6 exit 3: 17.2 and 17.4. R7 IDs for decisions and proposals: 17.4. R8 carried text: 17.3 and 17.8. R9 groups: 17.3. R10 ID shapes and
the registry: 17.7, 17.8, 17.12.2. R11 time: 17.6. R12 a screen: 17.3 and 17.12.18. R13 owner lines: 17.4. R14 the first lines and the
headings: 17.3. R15 the rest: 17.12.

The amendments after the first two adoptions (revision 2): A1 the legend goes after the work: 17.3. A2 the checker reads structure, never
wording: 17.8, 17.12.17. A3 what is printed from `detail`, and `shown`: 17.3. A4 causes may name records: 17.3 Rows, 17.4, 17.5. A5 a measure
on an item: 17.3 Rows. A6 success stated only where there is something to state: 17.3, 17.9. A7 the registry is extensible: 17.7. A8 a narrowed
view is not a case document: 17.3. A9 paths: 17.12.12. A10 grouping in the renderer: 17.3. A11 the surrogate bug and the registry argument:
17.12.22, 17.12.23. A12 the clarifications 17.12.21 to 17.12.26.

The changes after three adoptions (revision 3, `docs/decisions.md`, "Revision 3 of part 17"): C1 `beside`: 17.3 Rows, 17.3, 17.12.31. C2 citable
rows: 17.4. C3 IDs on outcomes and issues, `also`: 17.9, 17.3 Rows. C4 registry: 17.7, 17.4, 17.8. C5 a gap is printed once: 17.3. C6 a measure with
no kind: 17.3 Rows. C7 the kit samples views: 17.8. C8 one plan replacing or taking in another: 17.3, 17.5. C9 no network library: 17.12.27. C10
two disagreements: 17.3, 17.12.28. C11 the rest of the notes: 17.12.29 to 17.12.34. C12 `concerns`: 17.3 Rows. C13 `under`: 17.3 Rows. C14 a retired
upstream item is a cause: 17.5. C15 `arguments` and the cause `argument`: 17.3 Rows, 17.6. C16 the `goal` kind: the registry.

The changes after five adoptions (revision 4, `docs/decisions.md`, "Revision 4 of part 17"): D1 the one exception to "no module calls another": 17.10.
D2 the registry for `plans` and `eval`: 17.7. D3 two reader bugs: 17.12.35. D4 size limits by kind: 17.4. D5 an outcome never changes the item it names:
17.5, 17.3. D6 `lane`: 17.3. D7 `for`: 17.3 Rows. D8 `member`: 17.3 Rows. D9 answers are inputs either way: 17.10. D10 `not_taken_in`: 17.3 Rows,
17.5. D11 narrow tables: 17.3. D12 small clarifications: 17.3 Rows. D13 the rest of the notes: 17.12.36 to 17.12.39.

The fixes of revision 4.1 (`docs/decisions.md`, "Revision 4.1 of part 17"): E1 `phasedoc.check` accepts a `beside` row that names an answer asked
for directly (17.10, D9). E2 the kit reports the length of a document and never fails it (17.3, R12). E3 a `group` heading is at most 160
characters (17.3 Rows, groups). E4 the line under a table is under that table (17.3). E5 a proposed child is listed once (17.3).

The changes of revision 5 (`docs/decisions.md`, "Revision 5 of part 17, 2026-12-08"; numbered E1 to E10 there, and written "revision 5, E1" here so
that they are not taken for the E1 to E5 of 4.1): E1 a lesson reaches the module it is for: 17.4, 17.3 Rows (`read`), 17.12.40. E2 `acts`: 17.7, 17.9,
the registry, `describe` `phase.kinds`. E3 the hash in a record about an item is the item's: 17.9, the registry's `citable` notes. E4 a folder is its whole
tree: 17.4, 17.12.42. E5 rows that say the same thing are one row (`unused` `count` and `names`, `items` of a gap): 17.3 Rows, 17.3, 17.12.41. E6 what
"done" means for planning: 17.9. E7 a carried item is not "not carried": 17.5. E8 catalogues are inputs everywhere, and `phase --help`: 17.2, kit
rules `a-catalogue-is-an-input` and `phase-help-works`. E9 the forms fill themselves in, `hub missing`: 17.9. E10 the rest of the story's report: 17.12.43,
17.12.44.

Revision 6.2 (`docs/decisions.md`, "Revision 6 patch 2"; `part17_patch: 2`; `docs/revision-6.md` section 11): Q1, Q2, above in 17.4. 17.8 (both checkers keep the document's `made_at` whole when they set strings aside), the same-item gap's words, the kit.

Revision 6.1 (`docs/decisions.md`, "Revision 6 patch 1"; `part17_patch: 1`; `docs/revision-6.md` section 10): P1 to P9, above in 17.4. 17.3 Rows (`beside`), 17.4, 17.8 (the kit).

Revision 6.0 (`docs/decisions.md`, "Revision 6 of part 17, 2026-12-09"; `part17_revision: 6`, `part17_patch: 0`; `docs/revision-6.md`): delegated decisions: the records `hub-actions/1`, `hub-level/1` and `phase-notice/1`, the keys `origin`, `as_role` and `under` of a decision, the rule `counts`, the `under` of a `read` row and the list in `also`, rows about the same item, `phase.decisions` in `describe`: 17.3 Rows, 17.4, 17.7, 17.9, the kit rules of 17.8.

Revision 5.2 (`docs/decisions.md`, "Revision 5.2 of part 17, 2026-12-08"; `part17_patch: 2`): H1 an item addressed to a module asks for a change or for attention (`asks`; `noted`; `### For your attention`): 17.3 Rows, 17.4 E1 (f), the kit rule `an-item-for-attention-is-not-a-decision`. H2 the lesson rules do not apply to the module that writes the lessons, and `phase.lessons: "none"`: 17.4 E1 (g), 17.7. H3 a proposed child's words are on its parent's line, and the kit accepts it for a table row: 17.3. H4 `rests_on.member` may name any file and the checker does not look inside one it cannot read: 17.3 Rows. H5 a catalogue with no hash: 17.4. H6 scoring rows, one for each piece of work: 17.9. H7 the clarifications 17.12.45 to 17.12.50.

Revision 5.1 (`docs/decisions.md`, "Revision 5.1"; `part17_patch: 1`): E4 corrected: a folder is every regular file under it, not only its family records: 17.4. Dot files and `__pycache__` are skipped.
