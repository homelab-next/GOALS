"""The private overlay: only goals/ is read, only to add caution, and an answer that reads it is private."""
import json
import os
import unittest

from . import snapshots
from .records import authority, document, objective, put
from .support import inproc, run, tmp, write

STATED = "stated: this decision is a claim written in a file, not an authenticated record"
ROLES = '[roles]\n"Programme Director" = ["Holder One", "Holder Two"]\n"Auditor" = ["Holder Three"]\n'


def data(test, scope="documents and objectives", role="Programme Director", **over):
    root = tmp(test)
    put(root, document(1))
    put(root, objective(1))
    put(root, authority(1, role=role, decisions=[{"library": "goals", "gate": "approve", "scope": scope}], **over))
    return root


def overlay(test, roles=ROLES, **files):
    root = tmp(test)
    (root / "goals").mkdir()
    if roles is not None:
        write(root, "goals/roles.toml", roles)
    for name, body in files.items():
        write(root, name.replace("__", "/"), body)
    return root


class Reading(unittest.TestCase):
    def test_an_answer_that_reads_the_overlay_is_private_and_one_that_does_not_is_not(self):
        _, found, _ = inproc(["get", "DOC-0001"])
        self.assertFalse(found["private"])
        _, found, _ = inproc(["get", "DOC-0001", "--context", overlay(self, roles=None)])
        self.assertTrue(found["private"])

    def test_the_environment_names_the_private_folder_and_the_argument_wins(self):
        _, out, _ = run(["get", "DOC-0001", "--json"], env={"FAMILY_PRIVATE_DIR": str(overlay(self))})
        self.assertTrue(json.loads(out)["private"])

    def test_a_private_folder_that_cannot_be_read_or_has_no_goals_folder_is_a_note_and_exit_3(self):
        code, found, _ = inproc(["get", "DOC-0001", "--context", tmp(self) / "nowhere"])
        self.assertEqual(code, 3)
        self.assertIn("context: the private folder cannot be read, so nothing from it is used", found["notes"])
        code, found, _ = inproc(["get", "DOC-0001", "--context", tmp(self)])
        self.assertIn("context: the private folder has no goals/ folder, so nothing from it is used", found["notes"])

    def test_only_the_goals_folder_is_read(self):
        root = overlay(self, roles=None, learn__deciders="x", other__roles="[roles]")
        write(root, "learn/roles.toml", '[roles]\n"Programme Director" = ["Nobody"]\n')
        code, found, _ = inproc(["approve", "DOC-0001", "--by", "Anyone", "--date", "2026-03-04", "--context", root])
        self.assertEqual(code, 0)

    def test_the_catalogues_of_the_overlay_are_snapshots_and_the_command_line_wins(self):
        root = tmp(self)
        put(root, authority(1, decisions=[{"library": "hunt", "gate": "approve", "scope": "hunt:T1000"}],
                            references_checked=True, item_sha256="11" * 32,
                            catalogue={"library": "hunt", "version": "1.0.0", "content_sha256": snapshots.doc()["content_sha256"]}))
        ctx = overlay(self, roles=None)
        write(ctx, "goals/catalogues/hunt.json", snapshots.doc(version="1.1.0", items=(("T1000", "99" * 32),)))
        code, found, _ = inproc(["get", "AUT-0001", "--data", root, "--context", ctx])
        self.assertEqual((code, found["data"]["staleness"]), (3, "stale"))
        fresh = write(tmp(self), "h.json", snapshots.doc())
        code, found, _ = inproc(["get", "AUT-0001", "--data", root, "--context", ctx, "--catalogue", fresh])
        self.assertEqual((code, found["data"]["staleness"]), (0, "fresh"))

    def test_a_bad_overlay_file_is_a_note_that_names_it_inside_goals_never_a_path(self):
        ctx = overlay(self, roles=None)
        write(ctx, "goals/catalogues/Not-A-Token.json", "{}")
        write(ctx, "goals/catalogues/hunt.json", "nope")
        _, found, _ = inproc(["get", "DOC-0001", "--context", ctx])
        text = json.dumps(found)
        self.assertIn("goals/catalogues/hunt.json", text)
        self.assertNotIn(str(ctx), text)

    def test_a_link_in_the_overlay_is_not_followed(self):
        ctx = overlay(self, roles=None)
        real = write(tmp(self), "r.toml", ROLES)
        os.symlink(real, ctx / "goals" / "roles.toml")
        code, found, _ = inproc(["approve", "DOC-0001", "--by", "Holder One", "--date", "2026-03-04", "--context", ctx])
        self.assertEqual(code, 1)                    # the link is unreadable, so no one holds a role
        self.assertTrue(any("cannot be read as TOML" in n for n in found.get("notes", [])) or found["ok"] is False)


class Roles(unittest.TestCase):
    def decide(self, by, root=None, ctx=None, word="approve", target="DOC-0001", date="2026-03-04"):
        root = root or data(self)
        ctx = ctx or overlay(self)
        extra = ["--reason", "No"] if word == "reject" else []
        return inproc([word, target, "--by", by, "--date", date, *extra, "--data", root, "--context", ctx])

    def test_a_holder_of_a_role_a_stored_authority_lets_approve_the_kind_may_approve(self):
        code, found, _ = self.decide("Holder One")
        self.assertEqual(code, 0)
        self.assertEqual(found["notes"][0], STATED)
        self.assertTrue(found["private"])
        self.assertTrue(any("holds a role the private folder lists" in n for n in found["notes"]))

    def test_the_names_are_compared_by_their_one_line_reading_with_case_folded(self):
        self.assertEqual(self.decide("  holder   ONE ")[0], 0)

    def test_a_name_that_holds_no_role_is_refused_exit_1_and_nothing_is_written(self):
        root = data(self)
        code, found, _ = self.decide("Somebody Else", root=root)
        self.assertEqual((code, found["error"]["code"]), (1, "rejected"))
        self.assertNotIn("Somebody Else", json.dumps(found))
        self.assertFalse((root / "decisions").exists())

    def test_a_holder_of_a_role_no_authority_covers_is_refused(self):
        self.assertEqual(self.decide("Holder Three")[0], 1)          # Auditor: no authority names it

    def test_an_authority_covers_only_what_its_scope_names(self):
        root = data(self, scope="objectives only")
        self.assertEqual(self.decide("Holder One", root=root)[0], 1)                         # a document
        self.assertEqual(self.decide("Holder One", root=root, target="OBJ-0001")[0], 0)      # an objective

    def test_a_scope_may_name_one_record_or_goals_colon_id(self):
        for scope in ("DOC-0001", "goals:DOC-0001", "the goals:document gate", "all documents."):
            with self.subTest(scope):
                self.assertEqual(self.decide("Holder One", root=data(self, scope=scope))[0], 0)
        self.assertEqual(self.decide("Holder One", root=data(self, scope="DOC-0002"))[0], 1)

    def test_only_an_entry_of_the_goals_library_with_a_gate_counts(self):
        root = tmp(self)
        put(root, document(1))
        put(root, authority(1, role="Programme Director", decisions=[{"library": "clear", "gate": "approve", "scope": "documents"}]))
        self.assertEqual(self.decide("Holder One", root=root)[0], 1)

    def test_a_lapsed_not_yet_valid_or_replaced_authority_lets_no_one(self):
        self.assertEqual(self.decide("Holder One", root=data(self, valid_until="2026-03-01"))[0], 1)
        self.assertEqual(self.decide("Holder One", root=data(self, valid_from="2026-03-05"))[0], 1)
        self.assertEqual(self.decide("Holder One", root=data(self, valid_until="2026-03-04"))[0], 0)       # the day itself
        root = data(self)
        put(root, authority(2, role="Auditor", replaces="AUT-0001",
                            decisions=[{"library": "goals", "gate": "approve", "scope": "documents"}]))
        self.assertEqual(self.decide("Holder One", root=root)[0], 1)                         # replaced
        self.assertEqual(self.decide("Holder Three", root=root)[0], 0)

    def test_a_reject_is_checked_the_same_way(self):
        self.assertEqual(self.decide("Holder One", word="reject")[0], 0)
        self.assertEqual(self.decide("Nobody", word="reject")[0], 1)

    def test_with_no_stored_authority_no_one_may_be_named(self):
        root = tmp(self)
        put(root, document(1))
        self.assertEqual(self.decide("Holder One", root=root)[0], 1)

    def test_a_roles_file_that_cannot_be_read_names_no_one(self):
        for body in ("= = =", "roles = 5", '[roles]\n"A" = "not a list"\n', '[roles]\n"A" = [1]\n'):
            with self.subTest(body):
                code, found, _ = self.decide("Holder One", ctx=overlay(self, roles=body))
                self.assertEqual(code, 1)

    def test_without_a_roles_file_anyone_may_be_named_as_before(self):
        self.assertEqual(self.decide("Anyone", ctx=overlay(self, roles=None))[0], 0)

    def test_the_overlay_only_adds_caution_it_never_admits_what_would_be_refused_without_it(self):
        # whatever is refused without the overlay is refused with it
        root = data(self)
        for argv in (["approve", "DOC-0009"], ["approve", "DEC-0001"], ["reject", "DOC-0001"]):
            a = inproc([*argv, "--by", "Holder One", "--date", "2026-03-04", "--data", root])
            b = inproc([*argv, "--by", "Holder One", "--date", "2026-03-04", "--data", root, "--context", overlay(self)])
            if a[0] != 0:
                self.assertNotEqual(b[0], 0, argv)

    def test_a_holder_is_still_only_a_claim_and_the_overlay_sets_no_state_or_gate(self):
        root = data(self)
        ctx = overlay(self, roles='state = "approved"\n[gate]\nlevel = "none"\n' + ROLES)
        self.decide("Holder One", root=root, ctx=ctx)
        _, found, _ = inproc(["get", "DOC-0001", "--data", root, "--context", ctx])
        self.assertEqual(found["data"]["state"], "approved-stated")

    def test_the_person_of_a_role_is_never_in_a_public_output(self):
        _, out, _ = run(["describe", "--json"], env={"FAMILY_PRIVATE_DIR": str(overlay(self))})
        self.assertNotIn("Holder", out)


if __name__ == "__main__":
    unittest.main()
