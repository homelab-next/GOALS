"""`goals add`: every row of the design's intake tables, the unreadable cases, the caps, the body file, the reference check and
the write itself (once, whole, checked first)."""
import json
import os
import unittest
from unittest import mock

from goalslib import checkhook, store
from goalslib.canon import sha256
from . import snapshots
from .records import document, objective, put
from .support import inproc, tmp, write

DOC = 'schema = "goals-document/1"\nlevel = "operational"\ntitle = "A title"\nissuer = "A role"\nissued = "2026-02-02"\n'
OBJ = 'statement = "Do it"\nlevel = "tactical"\nparent_document = "DOC-0001"\n[[measures]]\nname = "n"\ntarget = "t"\nobserved = "o"\n'
LINE = 'name = "A line"\nobjectives = ["OBJ-0001", "OBJ-0002"]\nend_state = "Done"\n'
AUT = 'role = "A Role"\nissued_by = "DOC-0001"\n[[decisions]]\nlibrary = "clear"\ngate = "approve"\nscope = "x"\n'


def stored(root, folder, ident):
    return json.loads((root / folder / f"{ident}.json").read_text(encoding="utf-8"))


class Stored(unittest.TestCase):
    def add(self, kind, body, root=None, extra=()):
        root = root or tmp(self)
        path = write(tmp(self), "in.toml", body)
        code, found, err = inproc(["add", kind, path, "--date", "2026-03-03", "--data", root, *extra])
        return root, code, found

    def test_a_document_is_stored_whole_with_its_hash(self):
        root, code, found = self.add("document", DOC)
        self.assertEqual((code, found["data"]["stored"], found["data"]["files"][0]["id"]), (0, 1, "DOC-0001"))
        self.assertEqual(stored(root, "documents", "DOC-0001"), {
            "schema": "goals-document/1", "id": "DOC-0001", "level": "operational", "title": "A title", "issuer": "A role",
            "issued": "2026-02-02", "review_date": None, "body_file": None, "body_sha256": None, "replaces": None,
            "defaults": [], "gap_notes": [], "created": "2026-03-03",
            "content_hash": sha256({"level": "operational", "title": "A title", "issuer": "A role", "issued": "2026-02-02",
                                    "review_date": None, "body_sha256": None, "replaces": None})})

    def test_the_other_kinds_are_stored_in_their_folders(self):
        root = tmp(self)
        for kind, body, folder, ident in (("objective", OBJ, "objectives", "OBJ-0001"), ("line", LINE, "lines", "LOE-0001"),
                                          ("authority", AUT, "authorities", "AUT-0001")):
            self.add(kind, body, root)
            self.assertEqual(stored(root, folder, ident)["id"], ident)
        self.assertEqual(stored(root, "lines", "LOE-0001")["objectives"], ["OBJ-0001", "OBJ-0002"])
        self.assertEqual(stored(root, "authorities", "AUT-0001")["decisions"],
                         [{"library": "clear", "gate": "approve", "scope": "x"}])

    def test_nothing_computed_is_stored(self):
        root, _, _ = self.add("document", DOC + 'state = "approved-stated"\ntrust_status = "tested"\n')
        record = stored(root, "documents", "DOC-0001")
        for key in ("state", "trust_status", "stale", "flags", "standing"):
            self.assertNotIn(key, record)

    def test_ids_are_highest_plus_one_in_sorted_file_name_order_and_a_gap_is_kept(self):
        root = tmp(self)
        put(root, document(4))
        a, b = write(tmp(self), "b.toml", DOC.replace("A title", "Second")), write(tmp(self), "a.toml", DOC)
        code, found, _ = inproc(["add", "document", b, a, "--date", "2026-03-03", "--data", root])
        self.assertEqual([(r["file"], r["id"]) for r in found["data"]["files"]], [("a.toml", "DOC-0005"), ("b.toml", "DOC-0006")])
        self.assertEqual(stored(root, "documents", "DOC-0005")["title"], "A title")

    def test_the_input_ids_and_dates_are_ignored_the_caller_supplies_the_date(self):
        root, _, found = self.add("document", DOC + 'id = "DOC-0042"\ncreated = "1999-01-01"\n')
        record = stored(root, "documents", "DOC-0001")
        self.assertEqual((record["id"], record["created"]), ("DOC-0001", "2026-03-03"))
        self.assertTrue(any("2 unknown keys ignored: created, id" == g for g in found["data"]["files"][0]["gaps"]))

    def test_json_is_read_as_well_as_toml(self):
        root, code, _ = self.add("objective", json.dumps({"statement": "S", "level": "strategic", "parent_document": "DOC-0001"}))
        self.assertEqual((code, stored(root, "objectives", "OBJ-0001")["statement"]), (0, "S"))

    def test_without_data_nothing_is_written_and_the_ids_are_those_it_would_take(self):
        path = write(tmp(self), "in.toml", DOC)
        code, found, _ = inproc(["add", "document", path, "--date", "2026-03-03"])
        self.assertEqual((code, found["data"]["written"], found["data"]["files"][0]["result"]), (0, False, "would-store"))
        self.assertEqual(found["data"]["files"][0]["id"], "DOC-0006")           # after the five shipped examples
        self.assertIn("nothing was stored: no --data folder was given; the IDs shown are those it would take", found["notes"])

    def test_a_write_leaves_no_temporary_file_and_never_replaces_a_record(self):
        root, _, _ = self.add("document", DOC)
        self.assertEqual(sorted(os.listdir(root / "documents")), ["DOC-0001.json"])
        from goalslib import write as w
        with self.assertRaises(FileExistsError):
            w.once(str(root / "documents"), "DOC-0001.json", "x")
        self.assertEqual(sorted(os.listdir(root / "documents")), ["DOC-0001.json"])

    def test_a_number_taken_since_the_folder_was_read_moves_on_to_the_next(self):
        from goalslib import write as w
        real, first = w.once, []

        def once(path, name, body):
            if not first:
                first.append(1)
                real(path, "DOC-0001.json", "taken by someone else")
            return real(path, name, body)

        root = tmp(self)
        path = write(tmp(self), "in.toml", DOC)
        with mock.patch.object(w, "once", side_effect=once):
            code, found, _ = inproc(["add", "document", path, "--date", "2026-03-03", "--data", root])
        self.assertEqual((code, found["data"]["files"][0]["id"]), (0, "DOC-0002"))
        self.assertEqual((root / "documents" / "DOC-0001.json").read_text(), "taken by someone else")

    def test_the_same_content_twice_is_stored_once_and_names_the_match(self):
        root = tmp(self)
        a, b = write(tmp(self), "a.toml", OBJ), write(tmp(self), "b.toml", OBJ)
        code, found, _ = inproc(["add", "objective", a, b, "--date", "2026-03-03", "--data", root])
        self.assertEqual((code, found["data"]["stored"], found["data"]["duplicates"]), (0, 1, 1))
        self.assertEqual(found["data"]["files"][1]["of"], "OBJ-0001")
        code, found, _ = inproc(["add", "objective", a, "--date", "2026-03-04", "--data", root])
        self.assertEqual((found["data"]["stored"], found["data"]["duplicates"]), (0, 1))
        self.assertEqual(sorted(os.listdir(root / "objectives")), ["OBJ-0001.json"])

    def test_a_kind_or_date_that_is_wrong_is_exit_2(self):
        path = write(tmp(self), "in.toml", DOC)
        code, found, _ = inproc(["add", "plan", path, "--date", "2026-03-03"])
        self.assertEqual((code, found["error"]["code"]), (2, "bad-input"))
        code, found, _ = inproc(["add", "document", path, "--date", "2026-02-30"])
        self.assertEqual((code, found["error"]["code"]), (2, "bad-input"))

    def test_no_file_given_stores_nothing_and_says_so(self):
        code, found, _ = inproc(["add", "document", "--date", "2026-03-03", "--data", tmp(self)])
        self.assertEqual((code, found["data"]["stored"]), (0, 0))
        self.assertIn("no file was given: nothing stored", found["notes"])

    def test_two_files_of_one_id_in_the_folder_refuse_a_write(self):
        root = tmp(self)
        put(root, document(1))
        write(root, "documents/DOC-0001-copy.json", document(1))
        path = write(tmp(self), "in.toml", DOC)
        code, found, _ = inproc(["add", "document", path, "--date", "2026-03-03", "--data", root])
        self.assertEqual((code, found["error"]["code"]), (1, "rejected"))


class Tables(unittest.TestCase):
    """The defaults and gap notes of design 2.4, row by row."""

    def gaps(self, kind, body):
        root = tmp(self)
        path = write(tmp(self), "in.toml", body)
        code, found, _ = inproc(["add", kind, path, "--date", "2026-03-03", "--data", root])
        self.assertIn(code, (0, 3), found)
        folder, prefix = {"document": ("documents", "DOC"), "objective": ("objectives", "OBJ"), "line": ("lines", "LOE"),
                          "authority": ("authorities", "AUT")}[kind]
        record = stored(root, folder, f"{prefix}-0001")
        return record["gap_notes"], record["defaults"], record

    def test_a_document_with_nothing(self):
        gaps, defaults, record = self.gaps("document", 'schema = "goals-document/1"\n')
        self.assertIn("required field missing: level", gaps)
        self.assertIn("title not stated", gaps)
        self.assertIn("issuer not stated", gaps)
        self.assertIn("required field missing: issued", gaps)
        self.assertEqual(defaults, ["level: other (default)"])
        self.assertEqual((record["level"], record["review_date"], record["body_file"], record["body_sha256"]),
                         ("other", None, None, None))

    def test_an_unknown_level_is_kept_as_other_with_the_note(self):
        gaps, defaults, record = self.gaps("document", DOC.replace("operational", "wartime"))
        self.assertEqual((record["level"], gaps, defaults), ("other", ["level not in the known list, kept as other"],
                                                             ["level: other (default)"]))

    def test_a_level_is_read_by_its_one_line_reading_and_other_is_known(self):
        self.assertEqual(self.gaps("document", DOC.replace("operational", " STRATEGIC "))[2]["level"], "strategic")
        self.assertEqual(self.gaps("document", DOC.replace("operational", "other"))[:2], ([], []))

    def test_an_objective_with_nothing(self):
        gaps, defaults, record = self.gaps("objective", 'schema = "goals-objective/1"\n')
        for want in ("statement not stated", "objective has no parent document", "objective has no measure"):
            self.assertIn(want, gaps)
        self.assertEqual((record["parent_objective"], record["measures"], record["parent_document"]), (None, [], None))

    def test_a_line_with_nothing(self):
        gaps, _, record = self.gaps("line", 'schema = "goals-line/1"\n')
        for want in ("line groups no objectives", "line states no end state"):
            self.assertIn(want, gaps)
        self.assertEqual(record["objectives"], [])

    def test_an_authority_with_nothing(self):
        gaps, defaults, record = self.gaps("authority", 'schema = "goals-authority/1"\n')
        for want in ("authority names no role", "authority names no decision scope", "authority names no issuing document"):
            self.assertIn(want, gaps)
        self.assertEqual(defaults, ["delegable: false (default)"])
        self.assertEqual((record["delegable"], record["valid_from"], record["valid_until"]), (False, None, None))

    def test_a_field_of_the_wrong_type_is_kept_as_a_gap_note(self):
        gaps, _, record = self.gaps("objective", 'statement = 5\nlevel = []\nparent_document = "x"\nmeasures = "m"\nparent_objective = 3\n')
        for want in ("wrong type: statement is not a text, read as missing", "wrong type: parent_document is not an id of this kind, read as none",
                     "wrong type: measures is not a list, read as empty", "wrong type: parent_objective is not an id of this kind, read as none"):
            self.assertIn(want, gaps)
        self.assertEqual(record["statement"], "")

    def test_a_date_that_is_not_one_is_a_note_and_none(self):
        gaps, _, record = self.gaps("authority", AUT.replace("[[decisions]]", 'valid_from = "2026-13-01"\nvalid_until = 5\n[[decisions]]'))
        self.assertEqual((record["valid_from"], record["valid_until"]), (None, None))
        self.assertIn("wrong type: valid_from is not a date written YYYY-MM-DD, read as none", gaps)

    def test_a_window_that_ends_before_it_starts_is_refused_by_the_checker(self):
        """valid_from after valid_until is G23 of the checker (the reconciliation's ruling): the add is refused with its reason
        and nothing is stored, the more careful reading than a stored window that is never valid."""
        root = tmp(self)
        path = write(tmp(self), "a.toml", AUT.replace("[[decisions]]", 'valid_from = "2026-05-01"\nvalid_until = "2026-04-01"\n[[decisions]]'))
        code, found, _ = inproc(["add", "authority", path, "--date", "2026-03-03", "--data", root])
        self.assertEqual((code, found["error"]["code"]), (1, "rejected"))
        self.assertEqual(found["error"]["problems"], ["G23 authorities/AUT-0001.json: valid_from is after valid_until"])
        self.assertEqual(os.listdir(root), [])

    def test_decision_entries_are_read_by_a_closed_rule(self):
        body = AUT + ('[[decisions]]\nlibrary = "hunt"\ngate = "none"\nscope = "lowers a gate"\n'
                      '[[decisions]]\nlibrary = "Not A Token"\ngate = "approve"\nscope = "x"\n'
                      '[[decisions]]\nlibrary = "hunt"\ngate = "TWO-PERSON"\nscope = ""\n'
                      '[[decisions]]\nlibrary = "newlib"\ngate = "two-person"\nscope = "kept"\n')
        gaps, _, record = self.gaps("authority", body)
        self.assertEqual([(e["library"], e["gate"]) for e in record["decisions"]], [("clear", "approve"), ("newlib", "two-person")])
        self.assertIn("decisions: 3 entries were not usable and left out", gaps)
        self.assertIn("library token not in the known list, kept as written", gaps)

    def test_a_gate_that_would_lower_a_library_gate_is_never_stored(self):
        _, _, record = self.gaps("authority", AUT.replace('"approve"', '"none"'))
        self.assertEqual(record["decisions"], [])

    def test_a_role_that_is_a_person_is_kept_as_written_never_judged(self):
        _, _, record = self.gaps("authority", AUT.replace("A Role", "Some Name"))
        self.assertEqual(record["role"], "Some Name")

    def test_a_text_is_one_printable_line_with_hidden_characters_said(self):
        gaps, _, record = self.gaps("document", DOC.replace("A title", "A\\ttitle\\u200b\\nover \\u0007lines"))
        self.assertEqual(record["title"], "A title over lines")
        self.assertIn("title: invisible or control characters were removed", gaps)


class Unreadable(unittest.TestCase):
    def run_add(self, kind, files, root=None):
        root = root or tmp(self)
        paths = [write(tmp(self), name, body) for name, body in files]
        code, found, _ = inproc(["add", kind, *paths, "--date", "2026-03-03", "--data", root])
        return root, code, found

    def test_the_three_unreadable_cases_each_with_its_reason(self):
        for body, reason in (("this is = = not toml", "is not valid TOML or JSON"), ("[1, 2]", "is not a table"),
                             ('schema = "goals-line/1"\n', 'does not say schema = "goals-document/1"'),
                             ('schema = 5\n', 'does not say schema = "goals-document/1"')):
            with self.subTest(body):
                _, code, found = self.run_add("document", [("a.toml", body)])
                self.assertEqual((code, found["error"]["code"]), (2, "bad-input"))
                self.assertIn(reason, found["error"]["problems"][0])

    def test_some_unreadable_files_store_the_readable_ones_and_exit_3(self):
        root, code, found = self.run_add("document", [("a.toml", "= = ="), ("b.toml", DOC), ("c.toml", "[1, 2]")])
        self.assertEqual((code, found["data"]["stored"], found["data"]["unreadable"]), (3, 1, 2))
        self.assertEqual([r["result"] for r in found["data"]["files"]], ["unreadable", "stored", "unreadable"])
        self.assertIn("file 1 (a.toml): is not valid TOML or JSON", found["notes"])
        self.assertTrue((root / "documents" / "DOC-0001.json").is_file())

    def test_every_file_is_a_stored_record_or_a_stated_reason(self):
        _, _, found = self.run_add("document", [("a.toml", DOC), ("b.toml", DOC), ("c.toml", "=")])
        for row in found["data"]["files"]:
            self.assertTrue(row["id"] or row["reason"] or row["of"], row)

    def test_a_file_that_is_missing_a_link_a_folder_or_too_large_is_named_with_its_reason(self):
        root = tmp(self)
        elsewhere = write(tmp(self), "t.toml", DOC)
        os.symlink(elsewhere, root / "link.toml")
        (root / "dir.toml").mkdir()
        big = write(root, "big.toml", b"# " + b"x" * (1 << 20) + b"\n")
        code, found, _ = inproc(["add", "document", root / "link.toml", root / "dir.toml", big, root / "none.toml",
                                 "--date", "2026-03-03", "--data", tmp(self)])
        self.assertEqual(code, 2)
        reasons = " | ".join(found["error"]["problems"])
        for want in ("is a symbolic link, which is not followed", "is not a regular file", "is larger than", "is not there"):
            self.assertIn(want, reasons)

    def test_a_file_that_is_not_utf8_is_unreadable_not_a_traceback(self):
        _, code, found = self.run_add("document", [("a.toml", b"\xff\xfe\x00 title")])
        self.assertEqual((code, found["error"]["code"]), (2, "bad-input"))


class Checker(unittest.TestCase):
    def test_the_hook_is_called_once_with_the_folder_as_it_would_be_after_the_write(self):
        root = tmp(self)
        put(root, document(1))
        seen = []
        with mock.patch.object(checkhook, "check_before_write", side_effect=lambda view, before=None: seen.append(dict(view)) or []):
            a, b = write(tmp(self), "a.toml", DOC), write(tmp(self), "b.toml", DOC.replace("A title", "B"))
            code, _, _ = inproc(["add", "document", a, b, "--date", "2026-03-03", "--data", root])
        self.assertEqual((code, len(seen)), (0, 1))
        self.assertEqual(sorted(seen[0]), ["documents/DOC-0001.json", "documents/DOC-0002.json", "documents/DOC-0003.json"])
        self.assertEqual(json.loads(seen[0]["documents/DOC-0003.json"])["title"], "B")
        self.assertTrue((root / "documents" / "DOC-0002.json").exists())

    def test_a_problem_refuses_the_write_with_exit_1_and_writes_nothing(self):
        root = tmp(self)
        path = write(tmp(self), "in.toml", DOC)
        with mock.patch.object(checkhook, "check_before_write", return_value=["a problem\nover two lines"]):
            code, found, _ = inproc(["add", "document", path, "--date", "2026-03-03", "--data", root])
        self.assertEqual((code, found["error"]["code"], found["error"]["problems"]), (1, "rejected", ["a problem over two lines"]))
        self.assertEqual(os.listdir(root), [])

    def test_the_hook_returns_no_problem_today(self):
        self.assertEqual(checkhook.check_before_write({}), [])

    def test_every_write_command_asks_once_and_a_read_never(self):
        root = tmp(self)
        path = write(tmp(self), "in.toml", DOC)
        with mock.patch.object(checkhook, "check_before_write", return_value=[]) as hook:
            inproc(["add", "document", path, "--date", "2026-03-03", "--data", root])
            inproc(["approve", "DOC-0001", "--by", "A", "--date", "2026-03-04", "--data", root])
            inproc(["reject", "DOC-0001", "--by", "B", "--date", "2026-03-05", "--reason", "No", "--data", root])
            self.assertEqual(hook.call_count, 3)
            inproc(["get", "DOC-0001", "--data", root])
            inproc(["list", "--data", root])
            inproc(["export", "--for", "strat2task", "--data", root])
            self.assertEqual(hook.call_count, 3)

    def test_a_refused_decision_writes_nothing(self):
        root = tmp(self)
        put(root, document(1))
        with mock.patch.object(checkhook, "check_before_write", return_value=["no"]):
            code, found, _ = inproc(["approve", "DOC-0001", "--by", "A", "--date", "2026-03-04", "--data", root])
        self.assertEqual((code, found["error"]["code"]), (1, "rejected"))
        self.assertFalse((root / "decisions").exists())


if __name__ == "__main__":
    unittest.main()
