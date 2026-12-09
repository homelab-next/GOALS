"""The shipped phase examples are made BY RUNNING THE LIBRARY: a test makes them again and compares the bytes. The upstream
document is Strat2Task's own shipped example, held equal to Strat2Task's where that repository sits beside this one."""
import json
import re
import unittest
from pathlib import Path

from goalslib.spine import REGISTRY, phasedoc
from . import make_phase_examples as make, phase_fixtures as fx
from .support import REPO, tmp

S2T = REPO.parent / "Strat2Task" / "examples"


def tree(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(Path(root).rglob("*")) if p.is_file()}


def data_of(path):
    return json.loads(path.read_text(encoding="utf-8").split("```json phase-document/1\n")[1].split("\n```")[0])


class Shipped(unittest.TestCase):
    def test_making_the_examples_again_gives_the_shipped_bytes(self):
        dest = tmp(self)
        make.build(dest)
        for name in ("inputs", "documents", "ranked"):
            self.assertEqual(tree(dest / name), tree(fx.BASE / name), name)

    @unittest.skipUnless((S2T / "cycle1" / "S2T_20261210T090000Z.md").is_file(), "Strat2Task is not beside this repository")
    def test_the_upstream_fixtures_are_strat2tasks_own_examples(self):
        self.assertEqual(fx.UP1.read_bytes(), (S2T / "cycle1" / "S2T_20261210T090000Z.md").read_bytes())
        self.assertEqual(fx.UP2.read_bytes(), (S2T / "cycle2" / "S2T_20261217T090000Z.md").read_bytes())

    def test_the_documents_are_the_three_cycles_and_every_one_passes_the_builders_check_alone_and_with_its_inputs(self):
        docs = {p.name: p for p in sorted((fx.BASE / "documents").iterdir())}
        self.assertEqual(sorted(docs), ["GOALS_20261211T090000Z.md", "GOALS_20261212T090000Z.md", "GOALS_20261218T090000Z.md"])
        inputs = fx.BASE / "inputs"
        owner = sorted((inputs / "owner").iterdir())
        given = {"GOALS_20261211T090000Z.md": [fx.UP1, *owner],
                 "GOALS_20261212T090000Z.md": [fx.UP1, inputs / "lines", inputs / "authorities"],
                 "GOALS_20261218T090000Z.md": [docs["GOALS_20261212T090000Z.md"], fx.UP2, inputs / "LEARN_20261216T090000Z.md",
                                               inputs / "decision.toml", inputs / "outcome.toml", inputs / "ledger.toml"]}
        for name, path in docs.items():
            with self.subTest(name):
                self.assertEqual(phasedoc.check(path, registry=REGISTRY)[0], [])
                self.assertEqual(phasedoc.check(path, given[name], registry=REGISTRY)[0], [])

    def test_the_ranked_example_passes_both_checkers_and_only_its_lines_carry_a_rank_row(self):
        doc = fx.BASE / "ranked" / "documents" / "GOALS_20261212T090000Z.md"
        given = [fx.UP1, fx.BASE / "ranked" / "lines", fx.BASE / "inputs" / "authorities"]
        self.assertEqual(phasedoc.check(doc, given, registry=REGISTRY)[0], [])
        ranks = {i["id"]: [b["text"] for b in i.get("beside", []) if b["label"] == "Rank"] for i in data_of(doc)["items"]}
        self.assertEqual({k: v for k, v in ranks.items() if v}, {"LOE-0001": ["1, where 1 is the most important"], "LOE-0002": ["2, where 1 is the most important"]})
        self.assertIn("LOE-0001: Rank: 1, where 1 is the most important", doc.read_text(encoding="utf-8"))

    def test_cycle_1_is_complete_with_no_gap_the_degraded_one_has_gaps_and_a_waiting_proposal(self):
        one, degraded = data_of(fx.BASE / "documents" / "GOALS_20261212T090000Z.md"), data_of(fx.BASE / "documents" / "GOALS_20261211T090000Z.md")
        self.assertEqual((one["gaps"], one["proposed"], len(one["items"])), ([], [], 6))
        self.assertEqual([i["id"] for i in one["items"] if i["kind"] == "goal"], ["GOAL-LOE-0001-E-01", "GOAL-LOE-0002-E-02"])
        self.assertEqual(len(degraded["gaps"]), 3 - 1)                  # the two objectives under no goal are ONE gap with items (revision 5, E5)
        self.assertEqual([g["items"] for g in degraded["gaps"] if g["id"] == "GAP-under-no-goal"], [["O-01", "O-02"]])
        self.assertEqual([p["id"] for p in degraded["proposed"]], ["LOE-0002"])
        self.assertFalse(any(i["kind"] == "goal" for i in degraded["items"]))

    def test_cycle_2_changes_two_goals_one_by_a_retired_task_and_one_retired_by_a_decision_and_one_lesson_waits(self):
        one, two = data_of(fx.BASE / "documents" / "GOALS_20261212T090000Z.md"), data_of(fx.BASE / "documents" / "GOALS_20261218T090000Z.md")
        self.assertEqual([(c["item"], c["change"], c["cause"]["kind"], c["cause"]["id"]) for c in two["changes"]],
                         [("GOAL-LOE-0001-E-01", "changed", "upstream-item", "T-05"), ("GOAL-LOE-0002-E-02", "retired", "decision", "dec-drop-goal")])
        before = {i["id"]: (i["sha256"], i["state"]) for i in one["items"]}
        same = [i for i, mark in before.items() if {i2["id"]: (i2["sha256"], i2["state"]) for i2 in two["items"]}[i] == mark]
        self.assertEqual(len(same), len(before) - 2)
        self.assertEqual([p["item"] for p in two["proposed"]], ["GOAL-LOE-0001-E-01"])

    def test_the_excerpt_of_the_handoff_document_is_the_shipped_data(self):
        text = (fx.REPO / "docs" / "phase-document.md").read_text(encoding="utf-8")
        lines = text.split("```json\n")[1].split("\n```")[0].split("\n")
        shipped = {i["id"]: i for i in data_of(fx.BASE / "documents" / "GOALS_20261218T090000Z.md")["items"]}
        self.assertEqual(len(lines), 2)
        for line in lines:
            row = json.loads(line)
            item = {k: v for k, v in shipped[row["id"]].items() if k not in ("rests_on", "carried", "sha256")}
            for beside, full in zip(row.get("beside", []), item.get("beside", [])):
                self.assertTrue(full["input"].startswith(beside["input"].rstrip(".")))
                beside["input"] = full["input"]
            self.assertEqual(row, item)

    def test_no_example_names_a_person_a_path_or_a_machine(self):
        for path in sorted(fx.BASE.rglob("*")):
            if path.is_file():
                text = path.read_text(encoding="utf-8")
                for pattern in ("/" + "home" + "/", "/" + "Users" + "/", r"/dev/shm", r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b"):
                    self.assertIsNone(re.search(pattern, text), f"{path.name}: {pattern}")


if __name__ == "__main__":
    unittest.main()
