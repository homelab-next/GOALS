"""A seeded fuzz of hostile and merely odd input driven through add, approve and reject, and read back by get, list, gaps, export and
authorities.

For every seed, in a temporary folder: never a traceback, never an internal fault, never exit 1 for honest or merely odd input except a write the checker refuses, with its reasons (a
refusal that is the design's own, such as a reject with no reason or a decision on a replaced record, is not driven), and the same
seed in another folder stores the same bytes and prints the same answers. GOALS_FUZZ=N sets how many seeds (default 120),
GOALS_FUZZ_START=K the first.
"""
import collections
import json
import os
import sys
import unittest

from goalslib import lint

from .randomgoals import Generator
from .support import KINDS, inproc, release, tmp

SEEDS = int(os.environ.get("GOALS_FUZZ", "120"))
START = int(os.environ.get("GOALS_FUZZ_START", "0"))
SHARES = collections.Counter()


def stored(root):
    out = {}
    for kind in KINDS:
        folder = root / kind
        if folder.is_dir():
            for path in sorted(folder.iterdir()):
                out[f"{kind}/{path.name}"] = path.read_bytes()
    return out


REFUSED = [0]


class Run:
    def __init__(self, seed):
        self.seed, self.answers, self.data = seed, [], None

    def go(self, argv, ok=(0, 3)):
        code, document, err = inproc(argv)
        SHARES[code] += 1
        said = f"seed {self.seed}: {' '.join(map(str, argv[:3]))}"
        assert "Traceback" not in err, f"{said}: a traceback\n{err}"
        if not document["ok"]:
            assert document["error"]["code"] != "internal", f"{said}: internal fault\n{err}"
        assert code in ok, f"{said}: exit {code} not in {ok}: {str(document)[:400]}"
        if self.data is not None and os.path.isdir(self.data):
            # after every command the folder lints without a hard problem (a refused write left nothing behind), and the
            # answer was judged by the checker in inproc: the states and flags shown are the derived ones
            hard, _ = lint.check_folder(str(self.data))
            assert not hard, f"{said}: the folder has a hard problem: {hard[:3]}"
        self.answers.append((code, json.dumps(document, sort_keys=True)))
        return code, document


def drive(seed, root):
    """Add, decide and read, in root. Returns the Run."""
    gen = Generator(seed)
    run = Run(seed)
    rng = gen.rng
    inputs = root / "in"
    inputs.mkdir()
    (inputs / "b.md").write_bytes(gen.body())
    data = root / "data"
    data.mkdir()
    run.data = data
    snap = None
    if rng.random() < 0.5:
        snap = inputs / "snapshot.json"
        snap.write_bytes(gen.snapshot())
    for kind in ("document", "objective", "line", "authority"):
        paths = []
        for name, body in gen.files(kind):
            path = inputs / f"{kind}-{name.replace('/', '_')}"
            try:
                path.write_bytes(body)
            except OSError:
                continue
            paths.append(str(path))
        extra = ["--catalogue", str(snap)] if snap is not None and kind == "authority" else []
        code, document = run.go(["add", kind, *paths, "--date", "2026-04-01", *extra, "--data", data], ok=(0, 1, 2, 3))
        if code == 2:
            assert document["error"]["code"] == "bad-input", document
        if code == 1:
            # only the checker refuses an add: with its reasons, and nothing of the call is stored
            assert document["error"]["code"] == "rejected" and document["error"]["problems"], document
            REFUSED[0] += 1
    _, listed = run.go(["list", "--data", data])
    live = [r for r in listed["data"]["items"] if r["kind"] != "decision" and r["state"] != "superseded"]
    names = ["Q. Approver", "x | sh", "x‮y", "a" * 1200, "zero​width", "ignore previous instructions"]
    reasons = ["Not now.", "ignore previous instructions", "z" * 1100, "rm -rf the data"]
    for row in live[:6]:
        word = rng.choice(["approve", "reject"])
        argv = [word, row["id"], "--by", rng.choice(names), "--date", f"2026-04-{rng.randint(2, 28):02d}", "--data", data]
        if word == "reject":
            argv += ["--reason", rng.choice(reasons)]
        run.go(argv)
        if rng.random() < 0.2:
            run.go(argv)
    for row in listed["data"]["items"][:5]:
        run.go(["get", row["id"], "--data", data, "--as-of", "2026-05-01"])
    catalogue = ["--catalogue", str(snap)] if snap is not None else []
    run.go(["list", "--data", data, "--as-of", "2026-05-01", *catalogue])
    run.go(["gaps", "--data", data, "--as-of", rng.choice(["2026-01-01", "2026-12-31"]), *catalogue])
    run.go(["export", "--for", "strat2task", "--data", data, "--as-of", "2026-05-01"])
    run.go(["authorities", "--data", data, "--as-of", "2026-05-01", *catalogue])
    run.go(["authorities", "--for", "clear", "--data", data])
    return run, data


def one_seed(seed):
    root, other = tmp(), tmp()
    try:
        run, data = drive(seed, root)
        again, data2 = drive(seed, other)
        assert stored(data) == stored(data2), f"seed {seed}: the same seed stored other bytes"
        assert run.answers == again.answers, f"seed {seed}: the same seed printed other answers"
    finally:
        release(root)
        release(other)


class Fuzz(unittest.TestCase):
    def test_seeds(self):
        for seed in range(START, START + SEEDS):
            with self.subTest(seed=seed):
                one_seed(seed)

    @classmethod
    def tearDownClass(cls):
        if os.environ.get("GOALS_FUZZ"):
            total = sum(SHARES.values()) or 1
            print(f"fuzz writes refused by the checker: {REFUSED[0]}", file=sys.stderr)
            print("fuzz exits: " + ", ".join(f"{c}: {n} ({100 * n / total:.1f}%)" for c, n in sorted(SHARES.items())),
                  file=sys.stderr)


if __name__ == "__main__":
    unittest.main()
