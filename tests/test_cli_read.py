"""The read commands over a data folder: get, list, gaps, catalogue, template, describe; their exits, notes and refusals."""
import json
import unittest

from .records import authority, decision, document, line, objective, put
from .support import CATALOGUES, EXAMPLES, inproc, run, run_json, tmp


class Get(unittest.TestCase):
    def test_a_record_with_its_state_flags_related_and_gaps(self):
        code, found, _ = inproc(["get", "DOC-0002", "--as-of", "2026-06-01"])
        self.assertEqual(code, 0)
        d = found["data"]
        self.assertEqual((d["kind"], d["state"], d["flags"], d["standing"]), ("document", "approved-stated", ["review-due"], None))
        self.assertEqual(d["gaps"], ["record DOC-0002 is review-due (review_date 2026-03-01 before as-of 2026-06-01)"])
        self.assertEqual([r["id"] for r in d["related"] if r["kind"] == "objective"], ["OBJ-0003", "OBJ-0004", "OBJ-0005", "OBJ-0006"])
        self.assertEqual(found["trust"]["line"], "status: drafted; state: approved-stated; flags: review-due")
        self.assertIn("stated: this decision is a claim written in a file, not an authenticated record", found["notes"])

    def test_without_as_of_the_answer_says_it_did_not_check(self):
        _, found, _ = inproc(["get", "DOC-0002"])
        self.assertEqual(found["data"]["flags"], [])
        self.assertIn("review-due, lapsed and not-yet-valid were not checked: no as-of date was given", found["notes"])
        _, found, _ = inproc(["get", "DOC-0002", "--as-of", "2026-06-01"])
        self.assertNotIn("review-due, lapsed and not-yet-valid were not checked: no as-of date was given", found["notes"])

    def test_a_section_and_an_unknown_section(self):
        _, found, _ = inproc(["get", "OBJ-0001", "--section", "measures"])
        self.assertIn("Median time to detect | target: under 8 hours", found["data"]["text"])
        code, found, _ = inproc(["get", "OBJ-0001", "--section", "nope"])
        self.assertEqual((code, found["error"]["code"]), (2, "unknown-section"))
        _, found, _ = inproc(["get", "OBJ-0003", "--section", "measures"])
        self.assertEqual(found["data"]["missing"], ["measures"])

    def test_an_unknown_id_is_exit_2_with_the_nearest_valid_ones(self):
        code, found, _ = inproc(["get", "DOC-0099"])
        self.assertEqual((code, found["ok"], found["error"]["code"]), (2, False, "unknown-id"))
        self.assertEqual(found["error"]["nearest"][0], "DOC-0005")

    def test_a_bad_id_or_date_is_exit_2(self):
        for argv in (["get", "x y"], ["get", "DOC-0001", "--as-of", "2026-13-01"], ["get", "DOC-0001", "--as-of", "June"]):
            with self.subTest(argv):
                code, found, _ = inproc(argv)
                self.assertEqual((code, found["error"]["code"]), (2, "bad-input"))

    def test_a_decision_shows_its_standing_and_the_stale_note(self):
        root = tmp(self)
        doc = document(1)
        put(root, doc)
        put(root, decision(1, doc, sha="0" * 64))
        code, found, _ = inproc(["get", "DEC-0001", "--data", root])
        self.assertEqual((code, found["data"]["standing"], found["data"]["state"]), (3, "stale", None))
        self.assertIn("stale: the decision was written against a different version of the record", found["notes"])
        code, found, _ = inproc(["get", "DOC-0001", "--data", root])
        self.assertEqual((code, found["data"]["state"]), (3, "draft"))
        self.assertIn("stale: the decision was written against a different version of the record", found["notes"])

    def test_a_superseded_record_says_what_replaces_it(self):
        _, found, _ = inproc(["get", "DOC-0004"])
        self.assertEqual(found["data"]["state"], "superseded")
        self.assertTrue(any(n.startswith("superseded: DOC-0005 replaces this record") for n in found["notes"]))

    def test_the_body_is_shown_line_by_line_and_a_changed_body_is_stale(self):
        _, found, _ = inproc(["get", "DOC-0001", "--section", "body"])
        self.assertIn("# Enterprise Security Strategy", found["data"]["text"])
        root = tmp(self)
        from shutil import copytree
        copytree(EXAMPLES, root / "d")
        (root / "d" / "documents" / "DOC-0001-body.md").write_text("changed\n", encoding="utf-8")
        code, found, _ = inproc(["get", "DOC-0001", "--data", root / "d"])
        self.assertEqual(code, 3)
        self.assertIn("stale: the body file differs from its body_sha256", found["notes"])

    def test_a_checked_authority_is_stale_against_a_snapshot_that_changed(self):
        snap = json.loads((CATALOGUES / "hunt-example.json").read_text(encoding="utf-8"))
        for item in snap["items"]:
            if item["id"] == "T1543.003":
                item["sha256"] = "ab" * 32
        from goalslib.canon import sha256
        snap["content_sha256"] = sha256({k: v for k, v in snap.items() if k != "content_sha256"})
        root = tmp(self)
        path = root / "hunt.json"
        path.write_text(json.dumps(snap), encoding="utf-8")
        code, found, _ = inproc(["get", "AUT-0003", "--catalogue", path])
        self.assertEqual((code, found["data"]["staleness"]), (3, "stale"))
        self.assertIn("stale: the target content has changed since this record was written", found["notes"])
        code, found, _ = inproc(["get", "AUT-0003", "--catalogue", CATALOGUES / "hunt-example.json"])
        self.assertEqual((code, found["data"]["staleness"]), (0, "fresh"))
        code, found, _ = inproc(["get", "AUT-0003"])
        self.assertEqual((code, found["data"]["staleness"]), (0, "not-known"))
        self.assertTrue(any(n.startswith("staleness not known") for n in found["notes"]))


class ListAndGaps(unittest.TestCase):
    def test_list_filters(self):
        _, found, _ = inproc(["list", "--kind", "objective", "--state", "draft"])
        self.assertEqual([r["id"] for r in found["data"]["items"]], ["OBJ-0002", "OBJ-0005", "OBJ-0006"])
        _, found, _ = inproc(["list", "--level", "strategic", "--kind", "document"])
        self.assertEqual([r["id"] for r in found["data"]["items"]], ["DOC-0001"])
        _, found, _ = inproc(["list", "--state", "superseded"])
        self.assertEqual([r["id"] for r in found["data"]["items"]], ["DOC-0004", "OBJ-0003"])

    def test_every_state_is_in_the_examples(self):
        _, found, _ = inproc(["list"])
        self.assertEqual({r["state"] for r in found["data"]["items"] if r["state"]},
                         {"draft", "approved-stated", "rejected-stated", "superseded"})
        self.assertEqual({r["standing"] for r in found["data"]["items"] if r["standing"]}, {"counts", "outweighed"})

    def test_a_query_and_a_limit_that_is_counted(self):
        _, found, _ = inproc(["list", "--query", "detection owner"])
        self.assertEqual([r["id"] for r in found["data"]["items"]], ["OBJ-0003", "OBJ-0005"])
        _, found, _ = inproc(["list", "--limit", "3"])
        self.assertEqual((len(found["data"]["items"]), found["data"]["more"], found["cut"]), (3, 23, True))

    def test_a_stated_word_is_never_shown_without_the_stated_note(self):
        _, found, _ = inproc(["list", "--state", "approved-stated"])
        self.assertIn("stated: this decision is a claim written in a file, not an authenticated record", found["notes"])

    def test_bad_filters_are_exit_2(self):
        for argv in (["list", "--state", "approved"], ["list", "--kind", "plan"], ["list", "--limit", "0"],
                     ["list", "--limit", "x"], ["list", "--query", "!!"]):
            with self.subTest(argv):
                code, found, _ = inproc(argv)
                self.assertEqual((code, found["error"]["code"]), (2, "bad-input"))

    def test_the_reserved_words_approved_and_rejected_are_never_a_state(self):
        _, found, _ = inproc(["list"])
        self.assertFalse({r["state"] for r in found["data"]["items"]} & {"approved", "rejected"})

    def test_gaps_say_every_gap_in_the_exact_wording(self):
        code, found, _ = inproc(["gaps", "--as-of", "2026-06-01"])
        self.assertEqual(code, 0)
        said = {g for row in found["data"]["items"] for g in row["gaps"]}
        for want in ("objective has no parent document", "document has no objective", "line names missing objective OBJ-0009",
                     "authority names no issuing document", "level tactical has no records",
                     "conflict: AUT-0001 and AUT-0004 cover (library, gate, scope) with different roles",
                     "authority AUT-0002 is lapsed (valid_until 2026-02-28 before as-of 2026-06-01)",
                     "record DOC-0002 is review-due (review_date 2026-03-01 before as-of 2026-06-01)",
                     "names no item of the hunt catalogue"):
            self.assertIn(want, said)
        self.assertEqual(found["data"]["total"], len(found["data"]["items"]))

    def test_a_gap_with_no_measure_is_stated_for_a_live_objective(self):
        root = tmp(self)
        put(root, document(1))
        put(root, objective(1, measures=[]))
        _, found, _ = inproc(["gaps", "--data", root])
        self.assertIn("objective has no measure", {g for r in found["data"]["items"] for g in r["gaps"]})

    def test_gaps_without_as_of_say_so_and_find_no_flag(self):
        _, found, _ = inproc(["gaps"])
        self.assertIn("review-due, lapsed and not-yet-valid were not checked: no as-of date was given", found["notes"])
        self.assertFalse([g for r in found["data"]["items"] for g in r["gaps"] if "lapsed" in g or "review-due" in g])

    def test_gaps_are_exit_0_and_a_damaged_folder_is_exit_3(self):
        root = tmp(self)
        put(root, document(1))
        (root / "objectives").mkdir()
        (root / "objectives" / "OBJ-0001.json").write_text("nope", encoding="utf-8")
        code, found, _ = inproc(["gaps", "--data", root])
        self.assertEqual(code, 3)
        self.assertIn("left out: objectives/OBJ-0001.json: not JSON", found["notes"])

    def test_the_overlay_is_not_read_for_a_gap_and_a_data_folder_that_is_not_there_is_exit_2(self):
        code, found, _ = inproc(["gaps", "--data", tmp(self) / "nowhere"])
        self.assertEqual((code, found["error"]["code"]), (2, "bad-input"))


class Catalogue(unittest.TestCase):
    def test_every_record_is_an_item_and_the_hash_recomputes(self):
        code, found, _ = run_json(["catalogue"])
        self.assertEqual((code, found["schema"], len(found["items"])), (0, "library-catalogue/1", 26))
        from goalslib.canon import sha256
        self.assertEqual(sha256({k: v for k, v in found.items() if k != "content_sha256"}), found["content_sha256"])
        self.assertEqual({i["kind"] for i in found["items"]}, {"document", "objective", "line", "authority", "decision"})

    def test_a_folder_with_a_rejected_part_is_exit_3(self):
        root = tmp(self)
        put(root, document(1))
        (root / "lines").mkdir()
        (root / "lines" / "LOE-0001.json").write_text("nope", encoding="utf-8")
        code, found, err = run_json(["catalogue", "--data", root])
        self.assertEqual((code, len(found["items"])), (3, 1))


class Template(unittest.TestCase):
    def test_each_kind_gives_a_skeleton_that_is_toml_and_reads_no_folder(self):
        import tomllib
        for kind in ("document", "objective", "line", "authority"):
            with self.subTest(kind):
                code, found, _ = inproc(["template", kind, "--data", tmp(self) / "nowhere"])
                self.assertEqual((code, found["ok"], found["private"]), (0, True, False))
                tomllib.loads(found["data"]["text"])
                self.assertIn(f"goals-{kind}/1", found["data"]["text"])

    def test_an_unknown_kind_is_exit_2(self):
        code, found, _ = inproc(["template", "plan"])
        self.assertEqual((code, found["error"]["code"]), (2, "unknown-argument"))

    def test_an_authority_template_names_a_role_never_a_person(self):
        _, found, _ = inproc(["template", "authority"])
        self.assertIn("never a person's name", found["data"]["text"])


class Describe(unittest.TestCase):
    def test_it_lists_the_schemas_commands_tools_and_words(self):
        code, found, _ = inproc(["describe"])
        self.assertEqual(code, 0)
        for schema in ("goals-document/1", "goals-objective/1", "goals-line/1", "goals-authority/1", "goals-decision/1",
                       "goals-context/1", "goals-authorities/1", "library-answer/1"):
            self.assertIn(schema, found["schemas"])
        self.assertEqual({c["name"] for c in found["commands"]}, {"describe", "catalogue", "get", "list", "gaps", "template",
                                                                   "export", "authorities", "check", "scenarios", "add", "approve", "reject"})
        self.assertEqual({c["name"]: c["action_effect"] for c in found["commands"] if c["action_effect"] == "changes"},
                         {"add": "changes", "approve": "changes", "reject": "changes"})
        self.assertEqual([t["name"] for t in found["tools"]], ["goals_describe", "goals_find", "goals_gaps", "goals_get", "goals_list"])
        self.assertEqual(found["vocab"]["states"], ["draft", "approved-stated", "rejected-stated", "superseded"])

    def test_describe_reads_no_data_folder_and_names_no_private_state(self):
        code, found, _ = inproc(["describe", "--data", tmp(self) / "nowhere", "--context", tmp(self)])
        self.assertEqual(code, 0)
        _, other, _ = inproc(["describe"])
        self.assertEqual(found, other)


class Command(unittest.TestCase):
    def test_a_command_line_that_cannot_be_read_is_unknown_argument_with_no_traceback(self):
        code, out, err = run(["get", "--json"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["error"]["code"], "unknown-argument")
        self.assertNotIn("Traceback", out + err)
        code, out, err = run(["add", "document", "--json"])           # --date is required
        self.assertEqual(code, 2)

    def test_the_text_form_prints_the_status_line_first(self):
        code, out, _ = run(["get", "OBJ-0001"])
        self.assertEqual((code, out.splitlines()[0]), (0, "status: drafted; state: approved-stated"))

    def test_the_words_approved_and_rejected_do_not_exist_as_states_in_any_output(self):
        for argv in (["list"], ["get", "OBJ-0001"], ["gaps"], ["export", "--for", "strat2task"], ["authorities"]):
            _, out, _ = run([*argv, "--json"])
            self.assertNotIn('"approved"', out)
            self.assertNotIn('"rejected"', out)


if __name__ == "__main__":
    unittest.main()
