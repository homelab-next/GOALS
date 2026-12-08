"""The store: records read field by field from a closed list; nothing computed is stored; odd files are left out and counted."""
import hashlib
import json
import unittest

from goalslib import store
from goalslib.canon import dumps
from .records import authority, decision, document, line, objective, put, whole
from .support import EXAMPLES, tmp, write


class Reading(unittest.TestCase):
    def test_the_shipped_examples_load_clean(self):
        found = store.read(EXAMPLES)
        self.assertEqual((found.notes, found.left_out), ([], 0))
        self.assertEqual([len(found.records[k]) for k in ("document", "objective", "line", "authority", "decision")],
                         [5, 6, 2, 5, 8])

    def test_an_unreadable_folder_is_an_error(self):
        with self.assertRaises(store.DataFolderError):
            store.read(tmp(self) / "nowhere")

    def test_a_key_the_schema_does_not_define_is_ignored_and_named(self):
        root = tmp(self)
        record = {**document(1), "state": "approved-stated", "trust_status": "tested"}
        write(root, "documents/DOC-0001.json", record)
        found = store.read(root)
        self.assertEqual(found.notes, ["2 unknown keys in DOC-0001 ignored: state, trust_status"])
        self.assertNotIn("state", found.records["document"]["DOC-0001"].fields)

    def test_a_record_hash_is_over_the_keys_its_schema_defines(self):
        a, b = tmp(self), tmp(self)
        put(a, document(1))
        write(b, "documents/DOC-0001.json", {**document(1), "extra": "anything"})
        self.assertEqual(store.read(a).records["document"]["DOC-0001"].sha256,
                         store.read(b).records["document"]["DOC-0001"].sha256)

    def test_a_field_of_the_wrong_type_is_read_as_its_default_and_counted(self):
        root = tmp(self)
        put(root, objective(1, measures="none", level=7, parent_document="x"))
        found = store.read(root)
        self.assertEqual(sorted(found.notes), ["bad value: level of OBJ-0001, read as its default",
                                               "bad value: measures of OBJ-0001, read as its default",
                                               "bad value: parent_document of OBJ-0001, read as its default"])
        self.assertEqual(found.records["objective"]["OBJ-0001"].fields["measures"], [])

    def test_a_missing_field_is_read_as_its_default_and_counted(self):
        root = tmp(self)
        record = line(1)
        del record["end_state"]
        write(root, "lines/LOE-0001.json", record)
        self.assertEqual(store.read(root).notes, ["missing field: end_state of LOE-0001, read as its default"])

    def test_two_files_of_one_id_are_both_left_out(self):
        root = tmp(self)
        put(root, document(1))
        write(root, "documents/DOC-0001-copy.json", document(1))
        found = store.read(root)
        self.assertEqual(found.notes, ["duplicate id: DOC-0001 appears in two files"])
        self.assertEqual((found.left_out, found.records["document"], found.duplicates["document"]), (2, {}, {"DOC-0001"}))

    def test_a_file_that_is_not_a_record_is_left_out_with_its_reason(self):
        root = tmp(self)
        write(root, "documents/DOC-0001.json", "{not json")
        write(root, "documents/DOC-0002.json", [1])
        write(root, "documents/DOC-0003.json", {**document(3), "schema": "goals-line/1"})
        write(root, "documents/DOC-0004.json", {**document(4), "id": "XYZ"})
        write(root, "documents/DOC-0005.txt", "x")
        write(root, "documents/DOC-0006.json", '{"a": 1, "a": 2}')
        write(root, "documents/DOC-0007.json", '{"x": NaN}')
        found = store.read(root)
        self.assertEqual(found.left_out, 7)
        self.assertEqual(sorted(n.split(": ", 2)[2] for n in found.notes),
                         sorted(["not JSON", "not an object", "its schema is not goals-document/1", "its id is not a DOC id",
                                 "not a .json file", "a key appears twice", "not JSON"]))

    def test_a_gap_in_numbering_is_kept_and_the_next_id_is_the_highest_plus_one(self):
        root = tmp(self)
        put(root, document(1))
        put(root, document(4))
        found = store.read(root)
        self.assertEqual(found.next_id("document"), "DOC-0005")
        self.assertEqual(found.next_id("decision"), "DEC-0001")

    def test_the_name_of_a_file_left_out_still_counts_for_the_number(self):
        root = tmp(self)
        write(root, "documents/DOC-0007.json", "broken")
        self.assertEqual(store.read(root).next_id("document"), "DOC-0008")

    def test_a_content_hash_that_does_not_recompute_is_noted(self):
        root = tmp(self)
        write(root, "documents/DOC-0001.json", {**document(1), "title": "changed by hand"})
        self.assertEqual(store.read(root).notes, ["content_hash of DOC-0001 is not the hash of its content"])

    def test_a_claim_of_a_check_with_nothing_to_show_is_not_believed(self):
        root = tmp(self)
        put(root, authority(1, references_checked=True))
        found = store.read(root)
        self.assertFalse(found.records["authority"]["AUT-0001"].fields["references_checked"])
        self.assertEqual(found.notes, ["bad value: references_checked of AUT-0001, read as its default"])

    def test_a_link_or_a_folder_in_place_of_a_kind_folder_is_left_out(self):
        root = tmp(self)
        write(root, "objectives", "a file where the folder goes")
        self.assertEqual(store.read(root).notes, ["left out: objectives: not a folder"])


class Body(unittest.TestCase):
    def test_the_body_is_read_and_its_hash_checked(self):
        root = tmp(self)
        body = "# A body\n"
        digest = hashlib.sha256(body.encode()).hexdigest()
        put(root, document(1, body_file="DOC-0001-body.md", body_sha256=digest))
        write(root, "documents/DOC-0001-body.md", body)
        found = store.read(root)
        self.assertEqual(found.notes, [])
        self.assertEqual(store.read_body(found, found.records["document"]["DOC-0001"]), (body, None))
        write(root, "documents/DOC-0001-body.md", body + "more")
        self.assertEqual(store.read_body(found, found.records["document"]["DOC-0001"])[1],
                         "stale: the body file differs from its body_sha256")

    def test_a_missing_body_is_said(self):
        root = tmp(self)
        put(root, document(1, body_file="DOC-0001-body.md", body_sha256="ab" * 32))
        found = store.read(root)
        self.assertEqual(store.read_body(found, found.records["document"]["DOC-0001"]), (None, "body file is not there"))

    def test_a_body_name_with_a_path_is_not_believed(self):
        root = tmp(self)
        write(root, "documents/DOC-0001.json", {**document(1), "body_file": "../secret.md", "body_sha256": "ab" * 32})
        found = store.read(root)
        self.assertIsNone(found.records["document"]["DOC-0001"].fields["body_file"])

    def test_a_body_that_is_a_link_is_not_followed(self):
        import os
        root = tmp(self)
        outside = write(tmp(self), "x.md", "secret\n")
        digest = hashlib.sha256(b"secret\n").hexdigest()
        put(root, document(1, body_file="DOC-0001-body.md", body_sha256=digest))
        os.symlink(outside, root / "documents" / "DOC-0001-body.md")
        found = store.read(root)
        self.assertEqual(store.read_body(found, found.records["document"]["DOC-0001"]), (None, "body file is not there"))


if __name__ == "__main__":
    unittest.main()
