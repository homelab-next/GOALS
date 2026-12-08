"""The invented example folder: it loads clean, covers every state and every gap, was made by running the library and holds no
real name, host, address or path."""
import re
import unittest

from goalslib import state, store
from .support import EXAMPLES, KINDS, REPO, inproc, run_json, tmp

from . import make_examples


class Examples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = store.read(EXAMPLES)
        cls.derived = state.derive(cls.store, "2026-06-01")

    def test_it_loads_clean(self):
        self.assertEqual((self.store.notes, self.store.left_out, self.derived.notes), ([], 0, []))

    def test_every_computed_state_flag_and_standing_is_there(self):
        self.assertEqual(set(self.derived.state.values()), {"draft", "approved-stated", "rejected-stated", "superseded"})
        flags = {f for kind in ("document", "authority") for r in self.store.ordered(kind) for f in self.derived.flags(r)}
        self.assertEqual(flags, {"review-due", "lapsed", "not-yet-valid"})
        self.assertEqual({v for v in self.derived.standing.values()}, {"counts", "outweighed"})

    def test_every_gap_of_the_decisions_is_there(self):
        _, found, _ = inproc(["gaps", "--as-of", "2026-06-01"])
        said = " | ".join(g for r in found["data"]["items"] for g in r["gaps"])
        for want in ("objective has no parent document", "objective has no measure", "document has no objective",
                     "line names missing objective", "authority names no issuing document", "level tactical has no records",
                     "conflict: AUT-0001 and AUT-0004", "is lapsed", "is review-due", "names no item of the hunt catalogue"):
            self.assertIn(want, said)

    def test_a_reference_is_checked_in_one_authority_and_unchecked_in_another(self):
        f = {r.id: r.fields for r in self.store.ordered("authority")}
        self.assertTrue(f["AUT-0003"]["references_checked"])
        self.assertEqual(f["AUT-0003"]["catalogue"]["library"], "hunt")
        self.assertFalse(f["AUT-0005"]["references_checked"])

    def test_the_files_hold_no_path_address_or_name_of_a_real_place(self):
        text = "".join(p.read_text(encoding="utf-8") for p in EXAMPLES.rglob("*") if p.is_file())
        for sub in ("inputs", "catalogues"):
            text += "".join(p.read_text(encoding="utf-8") for p in (REPO / "goalslib" / "data" / sub).rglob("*") if p.is_file())
        for pattern in ("/" + "home" + "/", "/" + "Users" + "/", r"[A-Za-z]:\\", r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b",
                        r"@[A-Za-z0-9-]+\.", r"https?://"):
            self.assertIsNone(re.search(pattern, text), pattern)

    def test_no_authority_names_a_person(self):
        for record in self.store.ordered("authority"):
            self.assertRegex(record.fields["role"], r"^[A-Z][A-Za-z ]+$")

    def test_making_the_folder_again_gives_the_same_bytes(self):
        root = tmp(self)
        made = make_examples.build(root / "examples")
        for kind in KINDS:
            files = sorted(p.name for p in (EXAMPLES / kind).iterdir())
            self.assertEqual(sorted(p.name for p in (made / kind).iterdir()), files)
            for name in files:
                self.assertEqual((made / kind / name).read_bytes(), (EXAMPLES / kind / name).read_bytes(), name)

    def test_the_folder_is_in_the_package_data(self):
        self.assertIn("data/**/*", (REPO / "pyproject.toml").read_text(encoding="utf-8"))

    def test_a_decision_stale_by_hand_edit_is_a_fixture_made_from_a_copy(self):
        from .support import examples_copy
        root = examples_copy(self)
        path = root / "objectives" / "OBJ-0001.json"
        path.write_text(path.read_text(encoding="utf-8").replace("Detect an intrusion", "Detect any intrusion"), encoding="utf-8")
        code, found, _ = run_json(["get", "DEC-0004", "--data", root])
        self.assertEqual((code, found["data"]["standing"]), (3, "stale"))
        _, found, _ = run_json(["get", "OBJ-0001", "--data", root])
        self.assertEqual(found["data"]["state"], "draft")


if __name__ == "__main__":
    unittest.main()
