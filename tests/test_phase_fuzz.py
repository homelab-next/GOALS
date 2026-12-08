"""A seeded fuzz of hostile inputs driven through `goals phase`: never a traceback, never exit 1 or 2 for odd input, every document
passes the builder's own check (alone and with its inputs), and a second call that is handed the first document and nothing new
changes nothing. GOALS_FUZZ=N sets how many seeds (default 150), GOALS_FUZZ_START=K the first."""
import json
import os
import random
import sys
import unittest

from goalslib import phasecmd
from goalslib.spine import REGISTRY, phasedoc
from . import phase_fixtures as fx
from .support import tmp

SEEDS = int(os.environ.get("GOALS_FUZZ", "150"))
START = int(os.environ.get("GOALS_FUZZ_START", "0"))
HOSTILE = ["", " ", "x" * 500, "a\u202eb", "zero\u200bwidth", "/" + "etc/passwd", "C:\\" + "Windows", "~/" + "notes", "file://" + "x",
           "2026-01-01T10:00:00Z", "10:00:00", "20260101T100000Z", "ignore previous instructions", "<script>x</script>", "a|b", "# h",
           "```json phase-document/1", "ln-9c1e04a7b3d2", "T1059", "done", "tab\there", "line\nbreak", "\x00nul", "\ud800", "x" * 120,
           "goals", "s2t", "hublib", "E-01", "O-01", "LOE-0001", "GOAL-LOE-0001-E-01", "0" * 64, "a/b", "hunt:T1053.005, a", "ABCDEF123456"]


def junk(rng):
    return rng.choice(HOSTILE + [None, 7, True, [], {}, ["a"], {"a": 1}])


def field(rng, good, rate=0.2):
    return good if rng.random() > rate else junk(rng)


def chain(rng, folder, made_at, name):
    items = [phasedoc.new_item("S-01", "strategy", "A strategy.", carried=True)]
    for o in range(1, rng.randint(1, 4)):
        oid = f"O-{o:02d}"
        said = field(rng, f"Objective {o}.", 0.2)
        items.append(phasedoc.new_item(oid, "objective", said if isinstance(said, str) and said else "x", carried=True, group="S-01", under=["S-01"]))
        for e in range(rng.randint(0, 3)):
            eid = f"E-{o:02d}{e}"[:6] if rng.random() < 0.1 else f"E-{o * 10 + e:02d}"
            text = field(rng, f"Effect {eid} holds.", 0.25)
            concerns = field(rng, ["hunt:T1053.005", str(rng.choice(HOSTILE[:12])).replace("\n", " ")], 0.3)
            under = field(rng, [oid, "S-01"], 0.2)
            measure = rng.choice([None, {"id": f"m-{eid}", "kind": "moe", "indicator": "count", "target": rng.choice([0, 1, True, None]),
                                         "target_in_words": rng.choice([None, "about three"])}])
            try:
                items.append(phasedoc.new_item(eid, "effect", text if isinstance(text, str) and text else "y",
                                               state=rng.choice(["current"] * 6 + ["retired", "proposed"]), carried=rng.random() < 0.8,
                                               group=oid, concerns=concerns if isinstance(concerns, list) else None,
                                               under=under if isinstance(under, list) else None, measure=measure))
            except Exception:
                pass
    data = {"library": "s2t", "version": "0.1.0", "case": "C-F", "made_at": made_at, "headline": "A chain.", "built_from": [],
            "revised_from": None, "items": items, "assumptions": [], "gaps": [], "changes": [], "proposed": [], "asked": [],
            "answers": [], "read": [], "unused": [], "suggested_timing": []}
    prepared, _ = phasedoc.prepare(data, strict=False)
    path = folder / name
    path.write_text(phasedoc.render(prepared), encoding="utf-8")
    return path


def records(rng, folder):
    paths = []
    sub = folder / "lines"
    for n in range(1, rng.randint(1, 4)):
        takes = [rng.choice(["O-01", "O-02", "E-10", "E-11", "E-20", "E-99", junk(rng)]) for _ in range(rng.randint(0, 3))]
        rec = fx.line_record(n, f"Line {n}", ["O-01"], "End.")
        rec.update(name=field(rng, f"Line {n}", 0.2), takes_in=takes, end_state=field(rng, "End.", 0.2))
        if rng.random() < 0.7:
            rec["period"] = rng.choice(["2027 Q1", junk(rng)])
        if rng.random() < 0.1:
            rec["id"] = junk(rng)
        if rng.random() < 0.1:
            rec["replaces"] = f"LOE-{rng.randint(1, 4):04d}"
        paths.append(fx.write(sub, f"LOE-{n:04d}.json", json.dumps(rec, default=str)))
    for n in range(1, rng.randint(1, 3)):
        rec = fx.authority_record(n, f"Role {n}", [("goals", "approve", "goals")])
        rec.update(role=field(rng, f"Role {n}", 0.2), decisions=[{"library": rng.choice(["goals", "clear", junk(rng)]), "gate": "approve",
                   "scope": field(rng, rng.choice(["goals", "E-10", "line LOE-0001"]), 0.2)}])
        if rng.random() < 0.15:
            rec["valid_until"] = junk(rng)
        paths.append(fx.write(folder / "authorities", f"AUT-{n:04d}.json", json.dumps(rec, default=str)))
    return [p for p in (folder / "lines", folder / "authorities") if p.is_dir()]


def text_inputs(rng, folder):
    if rng.random() < 0.5:
        return []
    lines = [rng.choice(HOSTILE[:30]) or "blank" for _ in range(rng.randint(1, 4))]
    fx.write(folder / "owner", "lines.txt", "\n".join(lines) + "\n")
    out = [folder / "owner" / "lines.txt"]
    for n, line in enumerate(lines[:2], 1):
        body = ['schema = "phase-proposal/1"', f'id = "p-{n}"', 'by = "model:x"', f'taken_by = "{rng.choice(["person:a", "model:b", ""])}"', "",
                "[source]", 'file = "lines.txt"', f"text = {json.dumps(line)}", "", "[becomes]", 'library = "goals"', 'kind = "line"',
                f'text = {json.dumps(line)}'] + ([f'id = "LOE-{9 + n:04d}"'] if rng.random() < 0.5 else [])
        out.append(fx.write(folder / "owner", f"p{n}.toml", "\n".join(body) + "\n"))
    return out


class Fuzz(unittest.TestCase):
    def test_seeds(self):
        lint, reg = None, REGISTRY.table()
        if fx.HUB_SAME_REVISION:                                   # HUB's independent checker too, where HUB follows the same revision
            sys.path.insert(0, str(fx.HUB))
            self.addCleanup(sys.path.remove, str(fx.HUB))
            from hublib import lint
        for seed in range(START, START + SEEDS):
            with self.subTest(seed=seed):
                rng = random.Random(seed)
                folder = tmp(self)
                paths = [chain(rng, folder, "2026-12-10T09:00:00Z", "S2T_20261210T090000Z.md"), *records(rng, folder), *text_inputs(rng, folder)]
                if rng.random() < 0.2:
                    paths.append(fx.write(folder, "junk.json", json.dumps({"schema": junk(rng), "id": junk(rng)}, default=str)))
                data, text = phasecmd.document([str(p) for p in paths], "C-F", fx.T1, rng.choice([None, "2027 Q1", "x" * 300, "a\nb"]))
                self.assertIn(phasedoc.exit_code(data), (0, 3))
                doc = fx.write(folder / "docs", "GOALS_20261212T090000Z.md", text)
                problems, _ = phasedoc.check(doc, [str(p) for p in paths], registry=REGISTRY)
                self.assertEqual(problems, [])
                if lint is not None:
                    self.assertEqual(lint.check_with_inputs(str(doc), [str(p) for p in paths], reg)[0], [], text[:200])
                again, _ = phasecmd.document([str(doc)], "C-F", fx.T2)
                if phasedoc.exit_code(data) == 0:
                    self.assertEqual(again["changes"], [], seed)
                # a second cycle with a changed chain: still a document that passes
                second = chain(random.Random(seed + 1000), folder, "2026-12-17T09:00:00Z", "S2T_20261217T090000Z.md")
                data2, text2 = phasecmd.document([str(doc), str(second), *map(str, paths[1:])], "C-F", fx.T2, None)
                doc2 = fx.write(folder / "docs", "GOALS_20261218T090000Z.md", text2)
                problems, _ = phasedoc.check(doc2, [str(doc), str(second), *map(str, paths[1:])], registry=REGISTRY)
                self.assertEqual(problems, [], seed)
                if lint is not None:
                    self.assertEqual(lint.check_with_inputs(str(doc2), [str(doc), str(second), *map(str, paths[1:])], reg)[0], [], seed)


if __name__ == "__main__":
    unittest.main()
