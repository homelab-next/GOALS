# GOALS: the tests

Run them all (about a minute):

    python3 -m unittest discover -t . -s tests

One file: `python3 -m unittest tests.test_fuzz`. Nothing is left in a temporary folder (`tests/test_tmp_hygiene.py` holds that,
and every test makes its folders through `tests/support.py`).

## How the suite is organised

| Files | What they hold |
|---|---|
| `test_text`, `test_canon`, `test_danger` | the one-line reading, the hash, the danger screen |
| `test_store`, `test_state`, `test_cli_read`, `test_contract`, `test_mcp` | the records, the computed states and flags, the read commands, the family's shared contract test (copied unchanged but for its two path lines), the MCP server |
| `test_intake`, `test_intake_hostile`, `test_snapshot`, `test_decide` | each write command: every row of the design's tables, hostile input, the body file, the reference check, refusals |
| `test_context`, `test_export` | the private overlay; `goals-authorities/1` (and that the `goals-context/1` export is retired) |
| `test_rulings` | one test for each family ruling (LEARN's R1 to R21) that GOALS applies, for each ruling of the reconciliation (K1 to K20), and for each point of `docs/notes.md` that a test can hold |
| `test_examples`, `make_examples.py` | the shipped example folder is made by running the library; a test makes it again and compares the bytes |
| `test_scenarios` | the eleven scenarios of `goalslib/data/scenarios/`, each judged by the checker and broken at least eight ways |
| `test_lint`, `test_lint_independent`, `test_lint_leaf_mutation`, `lintdata.py` | the independent checker, written from the design alone |
| `test_fuzz`, `randomgoals.py` | the seeded fuzz |
| `test_bounds` | the caps of the design (100 files, 50 measures, 1000 characters, 20 gap notes, 20,000 snapshot items, the body, the MCP text) in time and size, with 3 times slack |
| `test_spine` | the vendored spine is HUB's code and contract text, byte for byte, where HUB is beside this repository and follows the same revision of part 17 (skipped cleanly otherwise); it stands alone |
| `test_phase`, `phase_fixtures.py` | `goals phase`: the phase spec row by row, the gaps, the owner's text, the cycles, the command, the forms, two screens, `describe` |
| `test_phase_contract` | HUB's conformance kit and independent checker against `goals phase` (where HUB is beside and follows the same revision), the same rules stated again with the builder's own check, the registry, the MCP tool `goals_phase` |
| `test_phase_examples`, `make_phase_examples.py` | the shipped phase examples (`goalslib/data/phase-examples`) are made by running the library; a test makes them again and compares the bytes; the upstream fixtures equal Strat2Task's where it is beside |
| `test_phase_fuzz` | the seeded fuzz of hostile inputs through `phase` (`GOALS_FUZZ=N` seeds, default 150 here too): never a traceback, every document passes the check, a second call changes nothing |
| `test_docs` | every README command runs and says the exit it says; the README says what is and is not built; no private data anywhere in the repository |

## The checker

The independent checker (design 13.1) is `goalslib/lint.py`, written by another author from the design alone: standard library
imports only, no `goalslib` import (an AST test holds that), and its tests (`test_lint`, `test_lint_independent`,
`test_lint_leaf_mutation`) build their folders by hand in `lintdata.py`, which states the hashes again. The library wires it in
twice: `goalslib/checkhook.py` runs it on the folder as it would be after a write and refuses a write that would ADD a hard
problem (`tests/test_intake.py` holds the tests of the hook), and `goals check` runs it over a folder.

The two statements of the design are held together by tests: every `--json` answer a test gets (`tests/support.py`, `inproc` and
`run_json`) goes through `lint.check_answer` and every export through `lint.check_export`, so the states and flags shown equal
`lint.derive_states` and the gaps listed equal `lint.derive_gaps`; the shipped examples lint clean (exit 0, no note); each scenario
is judged by the checker and then broken at least eight ways on a copy (`goalslib/breaks.py`), every break refused; the fuzz lints
the folder after every command. `test_rulings` holds one test for each ruling of the reconciliation (K1 to K20).

## The fuzz

`tests/test_fuzz.py` makes, from a seed, hostile and merely odd input files of the four kinds (missing and mistyped fields, unknown
words, planted instructions, command shapes, hidden and look-alike characters, texts and lists over their caps, files that are
not TOML, JSON files, body files up to the cap, catalogue snapshots good and bad) and drives them through `add`, `approve` and
`reject`, and reads them back with `get`, `list`, `gaps`, `export` and `authorities`, in a temporary folder. For every seed: no
traceback and no internal fault; no exit 1 for honest or merely odd input except a write the checker refuses, with its reasons; the folder lints without a hard problem after every command; and the same seed in another folder stores the same
bytes and prints the same answers.

    GOALS_FUZZ=N         how many seeds (default 120, about 15 seconds)
    GOALS_FUZZ_START=K   the first seed (default 0), to look at another stretch or to repeat one

With `GOALS_FUZZ` set, the run ends by printing the share of each exit code. A failing seed is repeatable: the same seed makes the
same files.

## What the tests do NOT prove

- That the design is right. The checker is a second reading of it, not a proof; where both read it wrong the same way, nothing fails.
- That a decision was made by the person it names. A decision is a claim written in a file; nothing authenticates it. No test can.
- That the danger screen catches every trap. It names what plainly is one and is no judge of meaning; a text it passes is still
  data that a person reads.
- That the fuzz covers all input. It is random from a fixed set of shapes; a long run (`GOALS_FUZZ=1500`) is evidence, not proof.
- Behaviour on another operating system, another Python version than the one the suite ran on, a very large folder, or a folder
  being written by two processes at once beyond the "number taken since the folder was read" case.
- Anything of the other libraries: GOALS reads their catalogue snapshots and never their content, and applies nothing.
- That the time budgets of `test_bounds` hold on a machine much slower than the development machine.

## HUB beside

The tests that hold this library against HUB (the spine equal to HUB's, the conformance kit, the independent checker) run where
HUB sits beside this repository AND its `hublib/phasedoc.py` says the same `REVISION` of part 17 as the vendored spine (2). A HUB
that has moved on judges a newer contract (revision 3 asks that a gap for a person be printed once, not twice), so they skip, saying why.
`GOALS_HUB=DIR` names another checkout of HUB (read only), for example one at the commit this spine was copied from.
