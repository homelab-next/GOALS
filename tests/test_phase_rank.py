"""A `goals-line/1` record may state `rank` (a whole number of 1 or more, 1 the most important; two lines may share one). `phase` lays it beside the
line's item as a `beside` row `Rank`, says nothing where the record states none, and does nothing else with it: no sort, no judgement."""
import unittest

from goalslib import lint
from goalslib.spine import REGISTRY, phasedoc
from . import phase_fixtures as fx
from .test_phase import Case, by_id, make
from .test_phase_revision5 import judged

LINE1, LINE2 = "LOE-0001", "LOE-0002"


def rows(item):
    return [b for b in item.get("beside", []) if b["label"] == "Rank"]


class Rank(Case):
    def rank(self, **ranks):
        for n, (name, takes, end) in enumerate((("Detect and respond", ["O-01"], "Found."), ("Reduce the attack surface", ["E-02"], "Cannot read.")), 1):
            ident = f"LOE-000{n}"
            extra = {"rank": ranks[ident]} if ident in ranks else {}
            fx.write(self.lines, f"{ident}.json", fx.line_record(n, name, takes, end, **extra))

    def doc(self, inputs=None, made_at=fx.T1):
        data, text, _ = make(inputs or self.paths, made_at=made_at, period=fx.PERIOD)
        return data, text

    def test_a_stated_rank_is_a_beside_row_of_the_lines_item_and_nothing_else_changes(self):
        self.rank()
        plain, _ = self.doc()
        self.rank(**{LINE1: 2, LINE2: 2})                                              # two lines may share one
        data, text = self.doc()
        for ident in (LINE1, LINE2):
            (row,) = rows(by_id(data)[ident])
            self.assertEqual((row["text"], row["id"]), ("2, where 1 is the most important", ident))
            self.assertEqual({k: v for k, v in by_id(data)[ident].items() if k not in ("beside", "rests_on", "sha256")},
                             {k: v for k, v in by_id(plain)[ident].items() if k not in ("beside", "rests_on", "sha256")})
        self.assertEqual([i["id"] for i in data["items"]], [i["id"] for i in plain["items"]])   # nothing is sorted by it
        self.assertIn(f"{LINE1}: Rank: 2, where 1 is the most important", text)

    def test_no_rank_no_row_and_the_document_is_the_one_made_before(self):
        data, _ = self.doc()
        self.assertEqual([rows(i) for i in data["items"]], [[] for _ in data["items"]])

    def test_a_rank_that_is_not_a_whole_number_of_1_or_more_is_read_as_none_and_is_said(self):
        for bad in (0, -1, "1", "2.5", True, None, [1]):
            with self.subTest(bad=bad):
                self.rank(**{LINE1: bad})
                data, text = self.doc()
                self.assertEqual(rows(by_id(data)[LINE1]), [])
                self.assertIn(f"ASM-rank-{LINE1}", {a["id"] for a in data["assumptions"]})

    def test_a_changed_rank_replaces_the_row_and_a_rank_taken_away_removes_it(self):
        self.rank(**{LINE1: 1})
        first, text = self.doc()
        old = fx.write(self.dir / "docs", "GOALS_20261212T090000Z.md", text)
        self.rank(**{LINE1: 3})
        second, _ = self.doc([old, *self.paths[1:]], made_at=fx.T2)
        self.assertEqual([r["text"] for r in rows(by_id(second)[LINE1])], ["3, where 1 is the most important"])
        self.assertEqual(second["changes"], [])                 # beside is outside the hash: a changed rank is the replaced row, citing the record
        self.rank()
        third, _ = self.doc([old, *self.paths[1:]], made_at=fx.T2)
        self.assertEqual(rows(by_id(third)[LINE1]), [])

    def test_the_documents_pass_both_checkers(self):
        self.rank(**{LINE1: 1, LINE2: 2})
        data, text = self.doc()
        doc = fx.write(self.dir / "docs", "GOALS_20261212T090000Z.md", text)
        judged(self, doc, self.paths)

    def test_every_rank_passes_both_checkers_ones_two_and_ten(self):
        for rank in (1, 2, 10):
            with self.subTest(rank=rank):
                self.rank(**{LINE1: rank, LINE2: rank})
                _, text = self.doc()
                doc = fx.write(self.dir / f"r{rank}", "GOALS_20261212T090000Z.md", text)
                judged(self, doc, self.paths)

    def test_the_record_check_names_a_bad_rank_and_accepts_a_good_one(self):
        folder = self.dir / "data"
        for name, rank, hard in (("good", 1, False), ("zero", 0, True), ("text", "1", True), ("flag", True, True)):
            rec = {**fx.line_record(1, name, ["O-01"], "x", rank=rank)}
            fx.write(folder / name / "lines", "LOE-0001.json", rec)
            problems, _ = lint.check_folder(folder / name)
            self.assertEqual(any("RANK" in p for p in problems), hard, (name, problems))


if __name__ == "__main__":
    unittest.main()
