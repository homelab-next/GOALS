"""Make the shipped example folder (goalslib/data/examples) BY RUNNING THE LIBRARY: nothing in it is hand-written.

    python3 -m tests.make_examples DEST      make the folder at DEST (a new or empty folder)
    python3 -m tests.make_examples --ship    replace the shipped folder with a fresh one

The inputs are the invented files under goalslib/data. The sequence is the one a person would type: five documents, five
objectives, two lines, five authorities (one checked against the invented hunt snapshot), then the decisions. A test makes
the folder again and compares it with the shipped one byte for byte. A stale decision needs a hand edit, so it is in test
fixtures, not here.
"""

import shutil
import sys
from pathlib import Path

from .support import CATALOGUES, EXAMPLES, INPUTS, KINDS, release, run, tmp


def files(prefix, count):
    return [INPUTS / f"{prefix}-{n}.toml" for n in range(1, count + 1)]


def steps():
    hunt = CATALOGUES / "hunt-example.json"
    out = [["add", "document", *files("doc", 5), "--date", "2026-01-10"],
           ["add", "objective", *files("obj", 6), "--date", "2026-01-15"],
           ["add", "line", *files("loe", 2), "--date", "2026-01-20"],
           ["add", "authority", *files("aut", 5), "--catalogue", hunt, "--date", "2026-01-25"]]
    out += [["approve", "DOC-0001", "--by", "Reviewer One", "--date", "2026-02-01"],
            ["reject", "DOC-0002", "--by", "Reviewer One", "--date", "2026-02-02", "--reason", "Not yet."],
            ["approve", "DOC-0002", "--by", "Reviewer One", "--date", "2026-02-10"],
            ["approve", "OBJ-0001", "--by", "Reviewer One", "--date", "2026-02-11"],
            ["reject", "OBJ-0004", "--by", "Reviewer One", "--date", "2026-02-12", "--reason", "Too broad for one year."],
            ["approve", "LOE-0001", "--by", "Reviewer One", "--date", "2026-02-13"],
            ["approve", "AUT-0001", "--by", "Reviewer One", "--date", "2026-02-14"],
            ["approve", "AUT-0002", "--by", "Reviewer One", "--date", "2026-02-14"]]
    return out


def build(dest):
    """Make the folder at dest; every command must exit 0 or 3 (a note), else RuntimeError names it."""
    dest = Path(dest)
    dest.mkdir(exist_ok=True)
    for argv in steps():
        code, out, err = run([*argv, "--data", dest])
        if code not in (0, 3):
            raise RuntimeError(f"{argv[0]} exited {code}: {out[:300]} {err[:300]}")
    return dest


def main(argv):
    if argv == ["--ship"]:
        work = tmp()
        try:
            made = build(work / "examples")
            for kind in KINDS:
                shutil.rmtree(EXAMPLES / kind, ignore_errors=True)
                shutil.copytree(made / kind, EXAMPLES / kind)
        finally:
            release(work)
        return 0
    if len(argv) == 1 and not argv[0].startswith("-"):
        build(argv[0])
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
