"""The caps of the design (13.5), held in time and in size. At each cap the work is done and nothing is lost silently; one past
it, the cut is counted. Each time budget is 3 times what the work takes on a slow machine, so a slow run does not fail it but
a loop that grew too long does."""
import json
import time
import unittest

from goalslib import mcp
from . import snapshots
from .records import authority, document, objective, put
from .support import inproc, tmp, write


class Timed:
    def __enter__(self):
        self.start = time.monotonic()
        return self

    def __exit__(self, *exc):
        self.seconds = time.monotonic() - self.start


class Folders(unittest.TestCase):
    def test_2000_records_are_listed_200_at_a_time_with_the_rest_counted(self):
        root = tmp(self)
        put(root, document(1))
        for n in range(1, 2001):
            put(root, objective(n, statement=f"objective {n}", measures=[]))
        with Timed() as took:
            code, found, _ = inproc(["list", "--data", root])
        self.assertEqual((len(found["data"]["items"]), found["data"]["more"], found["data"]["total"]), (200, 1801, 2001))
        self.assertTrue(found["cut"])
        self.assertLess(took.seconds, 3 * 10)
        with Timed() as took:
            code, found, _ = inproc(["gaps", "--data", root])
        self.assertEqual((code, len(found["data"]["items"])), (0, 200))
        self.assertLess(took.seconds, 3 * 10)

    def test_many_authorities_over_one_scope_name_20_conflicts_each_and_count_the_rest(self):
        root = tmp(self)
        put(root, document(1))
        for n in range(1, 301):
            put(root, authority(n, role=f"Role {n}"))
        with Timed() as took:
            code, found, _ = inproc(["get", "AUT-0001", "--data", root])
            code2, found2, _ = inproc(["authorities", "--data", root])
        self.assertLess(took.seconds, 3 * 10)
        self.assertEqual(sum(1 for g in found["data"]["gaps"] if g.startswith("conflict:")), 20)
        self.assertIn("cut: AUT-0001 conflicts with 299 authorities; 20 are shown", found["notes"])
        self.assertTrue(found["cut"])
        self.assertTrue(all(len(r["conflicts"]) <= 20 for r in found2["data"]["unapproved"]))

    def test_the_export_of_many_documents_and_objectives_is_quick(self):
        root = tmp(self)
        for n in range(1, 501):
            put(root, document(n))
            put(root, objective(n, parent_document=f"DOC-{n:04d}"))
        with Timed() as took:
            code, found, _ = inproc(["export", "--for", "strat2task", "--data", root])
        self.assertEqual((code, len(found["data"]["documents"])), (0, 500))
        self.assertLess(took.seconds, 3 * 10)


class Snapshots(unittest.TestCase):
    def test_a_snapshot_of_20000_items_is_read_and_one_more_is_counted(self):
        root, data = tmp(self), tmp(self)
        put(data, authority(1, decisions=[{"library": "hunt", "gate": "approve", "scope": "hunt:T00001"}]))
        found = snapshots.doc(items=[(f"T{n:05d}", "11" * 32) for n in range(20000)])
        path = write(root, "big.json", found)
        with Timed() as took:
            code, answer, _ = inproc(["gaps", "--data", data, "--catalogue", str(path)])
        self.assertEqual(code, 0)
        self.assertEqual([n for n in answer["notes"] if n.startswith("cut:")], [])
        self.assertLess(took.seconds, 3 * 5)
        more = snapshots.doc(items=[(f"T{n:05d}", "11" * 32) for n in range(20001)])
        path = write(root, "bigger.json", more)
        code, answer, _ = inproc(["gaps", "--data", data, "--catalogue", str(path)])
        self.assertEqual(code, 3)
        self.assertTrue(any(n.startswith("cut:") for n in answer["notes"]), answer["notes"])
        self.assertTrue(answer["cut"])


class Texts(unittest.TestCase):
    def test_a_body_of_100000_bytes_is_kept_whole_and_one_more_is_cut(self):
        src = tmp(self)
        write(src, "b.md", "a" * 100_000)
        write(src, "d.toml", 'level = "strategic"\ntitle = "T"\nissuer = "I"\nissued = "2026-01-01"\nbody_file = "b.md"\n')
        root = tmp(self)
        with Timed() as took:
            code, found, _ = inproc(["add", "document", src / "d.toml", "--date", "2026-03-03", "--data", root])
        self.assertEqual((code, found["cut"]), (0, False))
        self.assertLess(took.seconds, 3 * 2)
        self.assertEqual(len((root / "documents" / "DOC-0001-body.md").read_bytes()), 100_001)
        write(src, "b.md", "a" * 100_001)
        code, found, _ = inproc(["add", "document", src / "d.toml", "--date", "2026-03-04", "--data", root])
        self.assertEqual((code, found["cut"]), (3, True))

    def test_a_body_of_many_lines_is_shown_up_to_1000_lines_and_the_cut_is_counted(self):
        src = tmp(self)
        write(src, "b.md", "\n".join(f"line {n}" for n in range(1500)))
        write(src, "d.toml", 'level = "strategic"\ntitle = "T"\nissuer = "I"\nissued = "2026-01-01"\nbody_file = "b.md"\n')
        root = tmp(self)
        inproc(["add", "document", src / "d.toml", "--date", "2026-03-03", "--data", root])
        code, found, _ = inproc(["get", "DOC-0001", "--data", root])
        self.assertEqual(len(found["data"]["sections"]) > 0, True)
        self.assertIn("cut: the body of DOC-0001 has 1500 lines; 1000 are shown", found["notes"])
        self.assertTrue(found["cut"])

    def test_a_record_whose_every_text_is_at_the_cap_is_served_whole_or_cut_and_counted(self):
        root = tmp(self)
        put(root, document(1, title="ab " * 2000))
        code, found, _ = inproc(["get", "DOC-0001", "--data", root])
        self.assertEqual(len(found["data"]["title"]), 1000)
        self.assertTrue(found["cut"] and found["data"]["more"] >= 1)

    def test_mcp_text_and_message_caps(self):
        root = tmp(self)
        put(root, document(1, gap_notes=["x" * 1000] * 100, defaults=["y" * 1000] * 100))
        server = mcp.Server(str(root))
        line = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "goals_get", "arguments": {"id": "DOC-0001"}}})
        with Timed() as took:
            reply = server.answer(line.encode("utf-8"))
        self.assertLessEqual(len(reply["result"]["content"][0]["text"]), mcp.TEXT_CAP + 200)
        self.assertLess(len(json.dumps(reply).encode("utf-8")), 1_000_000)
        self.assertLess(took.seconds, 3 * 2)
        self.assertEqual((mcp.TEXT_CAP, mcp.MESSAGE_CAP), (60_000, 1_000_000))


if __name__ == "__main__":
    unittest.main()
