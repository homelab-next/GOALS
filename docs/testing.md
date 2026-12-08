# GOALS: the tests

Run them all (about 30 seconds):

    python3 -m unittest discover -t . -s tests

One file: `python3 -m unittest tests.test_fuzz`. Nothing is left in a temporary folder (`tests/test_tmp_hygiene.py` holds that,
and every test makes its folders through `tests/support.py`).

## How the suite is organised

| Files | What they hold |
|---|---|
| `test_text`, `test_canon`, `test_danger` | the one-line reading, the hash, the danger screen |
| `test_store`, `test_state`, `test_cli_read`, `test_contract`, `test_mcp` | the records, the computed states and flags, the read commands, the family's shared contract test (copied unchanged but for its two path lines), the MCP server |
| `test_intake`, `test_intake_hostile`, `test_snapshot`, `test_decide` | each write command: every row of the design's tables, hostile input, the body file, the reference check, refusals |
| `test_context`, `test_export` | the private overlay; `goals-context/1` and `goals-authorities/1` |
| `test_rulings` | one test for each family ruling (LEARN's R1 to R21) that GOALS applies, and for each point of `docs/notes.md` that a test can hold |
| `test_examples`, `make_examples.py` | the shipped example folder is made by running the library; a test makes it again and compares the bytes |
| `test_scenarios` | the eleven scenarios of `goalslib/data/scenarios/` |
| `test_fuzz`, `randomgoals.py` | the seeded fuzz |
| `test_bounds` | the caps of the design (100 files, 50 measures, 1000 characters, 20 gap notes, 20,000 snapshot items, the body, the MCP text) in time and size, with 3 times slack |
| `test_docs` | every README command runs and says the exit it says; the README says what is and is not built; no private data anywhere in the repository |

## The checker

The independent checker (design 13.1) is written by another author, from the design alone, in another working copy. It is NOT in
this repository yet. `goalslib/checkhook.py` is the one place it will be wired in: `check_before_write(folder_view)` is called
once by every writing command, with the folder as it would be after the write (a dict of each file's place to its text), and a
non-empty answer refuses the write (exit 1). `tests/test_intake.py` holds the tests of the hook itself (called once per write,
never on a read, refusal writes nothing). Until the checker is wired in, no test here compares the library with an independent
statement of the design: the shown state of a record is only compared with `goalslib/state.py`, so where the design is wrong the
same way for both, nothing fails.

## The fuzz

`tests/test_fuzz.py` makes, from a seed, hostile and merely odd input files of the four kinds (missing and mistyped fields, unknown
words, planted instructions, command shapes, hidden and look-alike characters, texts and lists over their caps, files that are
not TOML, JSON files, body files up to the cap, catalogue snapshots good and bad) and drives them through `add`, `approve` and
`reject`, and reads them back with `get`, `list`, `gaps`, `export` and `authorities`, in a temporary folder. For every seed: no
traceback and no internal fault; no exit 1 for honest or merely odd input; and the same seed in another folder stores the same
bytes and prints the same answers.

    GOALS_FUZZ=N         how many seeds (default 120, about 15 seconds)
    GOALS_FUZZ_START=K   the first seed (default 0), to look at another stretch or to repeat one

With `GOALS_FUZZ` set, the run ends by printing the share of each exit code. A failing seed is repeatable: the same seed makes the
same files.

## What the tests do NOT prove

- That the design is right. Nothing independent of the builder's reading of it is in the suite yet (see above).
- That a decision was made by the person it names. A decision is a claim written in a file; nothing authenticates it. No test can.
- That the danger screen catches every trap. It names what plainly is one and is no judge of meaning; a text it passes is still
  data that a person reads.
- That the fuzz covers all input. It is random from a fixed set of shapes; a long run (`GOALS_FUZZ=1500`) is evidence, not proof.
- Behaviour on another operating system, another Python version than the one the suite ran on, a very large folder, or a folder
  being written by two processes at once beyond the "number taken since the folder was read" case.
- Anything of the other libraries: GOALS reads their catalogue snapshots and never their content, and applies nothing.
- That the time budgets of `test_bounds` hold on a machine much slower than the development machine.
