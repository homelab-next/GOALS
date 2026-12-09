"""Make the shipped phase examples (goalslib/data/phase-examples/inputs and documents) BY RUNNING THE LIBRARY.

    python3 -m tests.make_phase_examples DEST      make the folders at DEST (a new or empty folder)
    python3 -m tests.make_phase_examples --ship    replace the shipped inputs and documents with fresh ones

The upstream document is Strat2Task's own shipped example (`upstream/`, copied, never made here). The inputs made here are
invented: the owner's lines and authorities in GOALS's record schema, the owner's lines as plain text with two proposals, a
LEARN-shaped document with one lesson for goals and one decision. `goals phase` is run on them: cycle 1 (the chain, the lines,
the authorities and a period), the degraded case (the chain and the owner's text), and cycle 2 (its own document, Strat2Task's
second document, the LEARN-shaped document and the decision). A test makes the folders again and compares them byte for byte.
"""

import json
import shutil
import sys
from pathlib import Path

from . import phase_fixtures as fx
from .support import run

SHIPPED = fx.BASE


def build(dest):
    """Make inputs/ and documents/ in `dest` (made if need be, empty) and return it."""
    dest = Path(dest)
    inputs, documents = dest / "inputs", dest / "documents"
    for folder in (inputs, documents):
        folder.mkdir(parents=True, exist_ok=True)
    lines, auth = fx.lines(inputs), fx.authorities(inputs)
    code, out, err = run(["phase", str(fx.UP1), str(lines), str(auth), "--case", fx.CASE, "--made-at", fx.T1, "--period", fx.PERIOD,
                          "--out", str(documents)])
    assert code == 0, err
    first = documents / out.strip()
    degraded = fx.owner_text(inputs)
    code, out, err = run(["phase", str(fx.UP1), *map(str, degraded), "--case", fx.CASE, "--made-at", fx.TD, "--out", str(documents)])
    assert code == 0, err
    data = json.loads(first.read_text(encoding="utf-8").split("```json phase-document/1\n")[1].split("\n```")[0])
    goal = next(i for i in data["items"] if i["id"] == "GOAL-LOE-0001-E-01")
    drop = next(i for i in data["items"] if i["id"] == "GOAL-LOE-0002-E-02")
    learn = fx.learn_document(inputs, goal["id"])
    # the second Strat2Task document changes this goal too (a task it stood on is retired): the person decides on the goal as the second
    # document reads it, so the decision is made from a first reading of cycle 2 that is not kept
    trial = dest / "trial"
    trial.mkdir()
    code, out, err = run(["phase", str(first), str(fx.UP2), "--case", fx.CASE, "--made-at", fx.T2, "--out", str(trial)])
    assert code == 0, err
    seen = json.loads((trial / out.strip()).read_text(encoding="utf-8").split("```json phase-document/1\n")[1].split("\n```")[0])
    shutil.rmtree(trial)
    drop = next(i for i in seen["items"] if i["id"] == drop["id"])
    decided = fx.decision(inputs, drop["id"], drop["sha256"])
    recorded = fx.outcome(inputs, goal["id"], goal["sha256"], goal["measure"]["id"], 0)
    scored = fx.ledger(inputs, goal["measure"]["id"])
    code, out, err = run(["phase", str(first), str(fx.UP2), str(learn), str(decided), str(recorded), str(scored), "--case", fx.CASE, "--made-at", fx.T2,
                          "--out", str(documents)])
    assert code == 0, err
    build_ranked(dest)
    return dest


def build_ranked(dest):
    """ranked/: ONE small example of lines that state `rank` (the first line 1, the second 2): the chain, the ranked lines and the authorities of
    `inputs/`, cycle 1. The line items carry a `beside` row `Rank`; nothing else differs from the unranked cycle 1."""
    dest = Path(dest)
    lines, documents = dest / "ranked" / "lines", dest / "ranked" / "documents"
    documents.mkdir(parents=True, exist_ok=True)
    for n, (name, objectives, end, rank) in enumerate((("Detect and respond", ["O-01"], "A persistence mechanism on a workstation is found within a day.", 1),
                                                        ("Reduce the attack surface", ["E-02"], "A standard account cannot read the credential store.", 2)), 1):
        fx.write(lines, f"LOE-000{n}.json", fx.line_record(n, name, objectives, end, rank=rank))
    code, out, err = run(["phase", str(fx.UP1), str(lines), str(dest / "inputs" / "authorities"), "--case", fx.CASE, "--made-at", fx.T1,
                          "--period", fx.PERIOD, "--out", str(documents)])
    assert code == 0, err


def main(argv):
    if argv[:1] == ["--ship"]:
        for name in ("inputs", "documents", "ranked"):
            if (SHIPPED / name).exists():
                shutil.rmtree(SHIPPED / name)
        build(SHIPPED)
    elif len(argv) == 1:
        build(argv[0])
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
