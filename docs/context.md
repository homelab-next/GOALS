# GOALS: the private overlay

GOALS reads one private folder besides the data folder: `--context DIR`, else the folder the environment variable
`FAMILY_PRIVATE_DIR` names (the argument wins). Only its `goals/` subfolder is read, and only two things in it:

| File | What it holds | Effect |
|---|---|---|
| `goals/catalogues/<token>.json` | one library's `catalogue --json` output (`library-catalogue/1`), named by the library's token (`hunt.json`) | a snapshot to check references and staleness against, for a library the command line gave none for. A snapshot given with `--catalogue` for the same library wins, usable or not. |
| `goals/roles.toml` | `[roles]` and then `"Role" = ["Name", ...]`: which PERSON holds which role | when the file is there, `--by` of `approve` and `reject` must be a holder of a role that some stored authority lets approve that record's kind; any other name is refused (exit 1) and nothing is written |

Who holds a role is private and never in public data: an authority record names the role only.

## Which roles may approve a kind

A stored authority lets its role approve a record when all of these hold: it is not replaced; the date given to `approve` or
`reject` (`--date`) is inside its `valid_from` and `valid_until` window (the day itself counts as inside); one of its decision
entries is of library `goals` with a gate word (`approve` or `two-person`); and that entry's scope text names the record's kind
(`document`, `objective`, `line`, `authority`, or the plural) or the record (`DOC-0001`, `goals:DOC-0001`), compared as whole words
in lower case. Names and roles are compared by their one-line reading with case folded. A name that holds none of those roles is
refused without the name being shown. With no stored authority at all, no one may be named while the file is there: to start a
folder, make the first records without `roles.toml`, or with a `--context` that has none.

## What the overlay cannot do (G26)

- It cannot lower a gate or remove a requirement: nothing in it sets a state, a trust word or a gate. A list of holders only
  refuses names; a name on it is still `approved-stated`, a claim written in a file, never an authenticated decision.
- It cannot make anything approved: an overlay file that holds `state = "approved"` or any other key changes nothing (those keys
  are never read).
- It cannot make a stale record fresh: a snapshot is more to compare with, and the command line's snapshot wins.
- It is never in a public output: an answer that read it says `private: true`. `describe` reads no folder at all (G24) and is the
  same wherever it is asked. No holder's name is ever printed in an answer.

## Hostile files

The overlay is read as hostile data, like every input:

- the `goals/` folder, the `catalogues/` folder and every file in them are read only when they are real (a link is never followed);
- `<token>.json` names must be a plain token (`[a-z][a-z0-9]{1,15}`); anything else is left out with a note, and a snapshot of
  another library than its name says is not used; at most 100 files are read (a cut is counted);
- a snapshot is read as `--catalogue` snapshots are (design 2.7: schema first, its hash must recompute, a size cap, at most 20,000
  item IDs);
- `roles.toml` is read to 64 KiB, as TOML; at most 200 roles and 200 names to a role are read (a cut is counted); each name is one
  printable line of at most 200 characters; a file that is not TOML, or holds no `[roles]` table of lists of texts, names no one
  until it is fixed or removed (the cautious reading of a file that is there but unreadable);
- every note names a file by its place inside `goals/` (screened if the name is odd) and never a path of the machine; a private
  folder that cannot be read, or that has no `goals/` folder, is a note and exit 3, and its path is not shown.

The MCP server reads the overlay from its own environment (`FAMILY_PRIVATE_DIR`) for snapshots only; no tool takes a folder, a
path or a person's name.
