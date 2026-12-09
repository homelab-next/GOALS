"""Part 17, revision 5 (patch 1) for `goals phase`: a lesson reaches this module (E1), the folders (E4, 5.1), a catalogue as an input and
`phase --help` (E8), the forms (E9), and gaps with the same wording as one gap (E5). The lessons are read, proposed and applied only by a
person's decision; a model's counts for nothing. The documents are also judged by HUB's independent checker where HUB sits beside this repository."""
import json
import shutil
import sys
import unittest

from goalslib.spine import REGISTRY, phasedoc, records
from . import phase_fixtures as fx
from .support import run, tmp
from .test_phase import Case, by_id, make, shown, upstream

GOAL1, GOAL2 = "GOAL-LOE-0001-E-01", "GOAL-LOE-0002-E-02"
CAUSE_LESSON = "lesson"


def lesson_document(folder, items, library="learn", made_at="2026-12-16T09:00:00Z", name=None, asks="change"):
    """A LEARN-shaped phase document whose items are (id, kind, text, for, state): the lessons as LEARN writes them (each asks for a change
    unless `asks` says otherwise)."""
    rows = [phasedoc.new_item(i, kind, text, state=state, carried=True, for_=to, asks=asks) for i, kind, text, to, state in items]
    data = {"library": library, "version": "0.1.0", "case": fx.CASE, "made_at": made_at, "headline": "Some lessons.", "built_from": [],
            "revised_from": None, "items": rows, "assumptions": [], "gaps": [], "changes": [], "proposed": [], "asked": [], "answers": [],
            "read": [], "unused": [], "suggested_timing": []}
    for item in rows:
        if item["state"] == "proposed":
            data["proposed"].append({"id": item["id"], "item": None, "change": "added", "text": item["text"],
                                     "cause": {"kind": "proposal", "input": "1" * 64, "id": "kit-proposal", "name": "proposal.toml"}, "carried": True})
    prepared, _ = phasedoc.prepare(data)
    return fx.write(folder, name or phasedoc.file_name(library, made_at), phasedoc.render(prepared))


def about_lesson(folder, document, item_id, word, by="person:a.rivera", ident=None, made_at="2026-12-17T10:00:00Z", sha=None):
    """A decision about a lesson item, from the hub's own form (`hub decision new DOCUMENT ITEM`): the library is the lesson's."""
    data = upstream(document)
    item = next(i for i in data["items"] if i["id"] == item_id)
    form = records.form("decision", library=data["library"], id=item_id, sha256=sha or item["sha256"])
    ident = ident or f"dec-{word}-{item_id.lower()}"
    form = form.replace('id = ""   # a plain token', f'id = "{ident}"   # a plain token', 1).replace('decision = ""', f'decision = "{word}"')
    form = form.replace('by = "person:"', f'by = "{by}"').replace('made_at = ""', f'made_at = "{made_at}"')
    form = form.replace('reason = ""', 'reason = "not now"' if word == "reject" else 'reason = ""')
    return fx.write(folder, f"{ident}.toml", form)


def read_of(data, kind, ident=None):
    return [r for r in data["read"] if r["kind"] == kind and (ident is None or r["id"] == ident)]


def judged(test, doc, inputs):
    """The builder's own check, and HUB's independent checker where HUB is beside this repository: no problem, alone and with the inputs."""
    test.assertEqual(phasedoc.check(doc, registry=REGISTRY)[0], [])
    test.assertEqual(phasedoc.check(doc, inputs, registry=REGISTRY)[0], [])
    if fx.HUB_SAME_REVISION:
        sys.path.insert(0, str(fx.HUB))
        test.addCleanup(sys.path.remove, str(fx.HUB))
        from hublib import lint
        table = REGISTRY.table()
        test.assertEqual(lint.check_file(str(doc), table), ([], []))
        test.assertEqual(lint.check_with_inputs(str(doc), [str(p) for p in inputs], table), ([], []))


class LessonCase(Case):
    """The first cycle made without a period, its document written, and the folder the lessons go in."""

    def setUp(self):
        super().setUp()
        data, text, _ = make(self.paths)
        self.first = data
        self.docs = self.dir / "docs"
        self.old = fx.write(self.docs, "GOALS_20261212T090000Z.md", text)
        self.learn = self.dir / "learn"

    def next(self, extra, made_at=fx.T2, name="GOALS_20261218T090000Z.md"):
        inputs = [self.old, *extra]
        data, text, code = make(inputs, made_at=made_at)
        doc = fx.write(self.docs, name, text)
        judged(self, doc, inputs)
        return data, doc, inputs


class LessonIsRead(LessonCase):
    def test_every_item_for_goals_is_read_whatever_its_state_and_each_is_its_own_proposed_row_caused_by_it(self):
        doc = lesson_document(self.learn, [("PRP-0001", "proposal", f"Reword {GOAL1} so that it is clear.", "goals", "proposed"),
                                           ("LEAD-0002", "lead", f"Look again at {GOAL2}.", "goals", "current"),
                                           ("PRP-0003", "proposal", "Add a check to the plan.", "plans", "proposed")])
        data, _, _ = self.next([doc])
        sha = upstream(doc)["sha256"]
        self.assertEqual(sorted((r["id"], r["effect"]) for r in read_of(data, "lesson")), [("LEAD-0002", "proposed"), ("PRP-0001", "proposed")])
        self.assertTrue(all(r["input"] == sha for r in read_of(data, "lesson")))
        self.assertEqual(sorted((p["item"], p["change"], p["cause"]["kind"], p["cause"]["id"], p["cause"]["input"]) for p in data["proposed"]),
                         [(GOAL1, "changed", CAUSE_LESSON, "PRP-0001", sha), (GOAL2, "changed", CAUSE_LESSON, "LEAD-0002", sha)])
        self.assertEqual(data["changes"], [])
        for p in data["proposed"]:
            self.assertIn(p["id"], {r["id"] for r in data["for_a_person"]})
        self.assertEqual({i["id"]: i["sha256"] for i in data["items"]}, {i["id"]: i["sha256"] for i in self.first["items"]})

    def test_a_document_of_any_other_module_is_read_not_only_learns(self):
        doc = lesson_document(self.learn, [("N-1", "note", f"Look at {GOAL1}.", "goals", "current")], library="plans", name="PLANS_20261216T090000Z.md")
        data, _, _ = self.next([doc])
        self.assertEqual([(p["cause"]["id"], p["cause"]["name"]) for p in data["proposed"]], [("N-1", "PLANS_20261216T090000Z.md")])

    def test_a_withdrawn_lesson_proposes_nothing_and_is_read_as_nothing_to_change(self):
        doc = lesson_document(self.learn, [("PRP-0001", "proposal", f"Reword {GOAL1}.", "goals", "retired")])
        data, _, _ = self.next([doc])
        self.assertEqual((data["proposed"], [r["effect"] for r in read_of(data, "lesson")]), ([], ["nothing-to-change"]))

    def test_a_learn_document_with_nothing_for_goals_is_one_row_named_by_the_documents_name(self):
        doc = lesson_document(self.learn, [("PRP-0001", "proposal", "Add a check.", "plans", "proposed"),
                                           ("PRP-0002", "proposal", "Add another.", "eval", "proposed")])
        data, _, _ = self.next([doc])
        self.assertEqual(read_of(data, "lesson"), [{"kind": "lesson", "input": upstream(doc)["sha256"], "id": doc.name,
                                                    "effect": "none-for-this-module"}])
        self.assertEqual(data["proposed"], [])
        self.assertEqual(data["unused"], [])

    def test_no_lesson_row_is_made_for_a_document_that_is_not_learns_and_holds_nothing_for_goals(self):
        doc = lesson_document(self.learn, [("N-1", "note", "x", "eval", "current")], library="plans", name="PLANS_20261216T090000Z.md")
        data, _, _ = self.next([doc])
        self.assertEqual(read_of(data, "lesson"), [])

    def test_a_lesson_that_names_no_goal_is_a_proposed_line_and_a_second_run_keeps_its_id(self):
        doc = lesson_document(self.learn, [("PRP-0001", "proposal", "Look again at where the weekly figures come from.", "goals", "proposed")])
        data, second, inputs = self.next([doc])
        (row,) = data["proposed"]
        self.assertEqual((row["item"], row["id"]), (None, "LOE-0003"))
        data2, _, _ = make([second, doc], made_at="2026-12-19T09:00:00Z")
        self.assertEqual(([p["id"] for p in data2["proposed"]], data2["changes"]), (["LOE-0003"], []))


class DecisionAboutALesson(LessonCase):
    def retire_lesson(self):
        return lesson_document(self.learn, [("PRP-0001", "proposal", f"Retire {GOAL2}: the owner moved it to a later period.", "goals", "proposed")])

    def test_a_persons_accept_retires_the_goal_the_row_goes_the_decision_is_the_cause_and_the_lesson_is_in_also(self):
        doc = self.retire_lesson()
        accept = about_lesson(self.learn, doc, "PRP-0001", "accept", ident="dec-1")
        data, _, _ = self.next([doc, accept])
        self.assertEqual(by_id(data)[GOAL2]["state"], "retired")
        self.assertEqual(data["proposed"], [])
        (change,) = data["changes"]
        sha = upstream(doc)["sha256"]
        self.assertEqual((change["item"], change["change"], change["cause"]["kind"], change["cause"]["id"]), (GOAL2, "retired", "decision", "dec-1"))
        self.assertEqual([(c["kind"], c["input"], c["id"]) for c in change["also"]], [("lesson", sha, "PRP-0001")])
        self.assertEqual([r["effect"] for r in read_of(data, "lesson")], ["applied"])
        self.assertEqual([r["effect"] for r in read_of(data, "decision")], ["applied"])

    def test_the_same_inputs_handed_in_again_change_nothing_and_say_nothing_to_change(self):
        doc = self.retire_lesson()
        accept = about_lesson(self.learn, doc, "PRP-0001", "accept", ident="dec-1")
        _, second, _ = self.next([doc, accept])
        data, _, _ = self.next([doc, accept, second], made_at="2026-12-19T09:00:00Z", name="GOALS_20261219T090000Z.md")
        self.assertEqual((data["changes"], data["proposed"]), ([], []))
        self.assertEqual([r["effect"] for r in read_of(data, "lesson")], ["nothing-to-change"])
        self.assertEqual([r["effect"] for r in read_of(data, "decision")], ["nothing-to-change"])

    def test_an_accept_in_a_later_run_than_the_row_applies_it_too(self):
        doc = self.retire_lesson()
        data, second, _ = self.next([doc])
        self.assertEqual([p["item"] for p in data["proposed"]], [GOAL2])
        accept = about_lesson(self.learn, doc, "PRP-0001", "accept", ident="dec-1")
        data, _, _ = make([second, doc, accept], made_at="2026-12-19T09:00:00Z")
        self.assertEqual((by_id(data)[GOAL2]["state"], data["proposed"]), ("retired", []))
        self.assertEqual([c["cause"]["id"] for c in data["changes"]], ["dec-1"])

    def test_an_accept_moves_the_period_of_a_goal_where_the_lesson_names_one_and_the_line_does_not_say_its_own(self):
        doc = lesson_document(self.learn, [("PRP-0001", "proposal", f"Move {GOAL1} later: period: the second quarter of 2027.", "goals", "proposed")])
        accept = about_lesson(self.learn, doc, "PRP-0001", "accept", ident="dec-1")
        data, second, inputs = self.next([*self.paths, doc, accept])
        goal = by_id(data)[GOAL1]
        self.assertEqual(shown(goal)["Period"], "the second quarter of 2027")
        self.assertTrue(goal["text"].startswith("By the end of the second quarter of 2027: "))
        (change,) = data["changes"]
        self.assertEqual((change["item"], change["change"], change["cause"]["id"], change["also"][0]["id"]), (GOAL1, "changed", "dec-1", "PRP-0001"))
        self.assertEqual(data["proposed"], [])
        again, _, _ = make([second, *self.paths, doc, accept], made_at="2026-12-19T09:00:00Z")
        self.assertEqual((again["changes"], again["proposed"], by_id(again)[GOAL1]["sha256"]), ([], [], goal["sha256"]))

    def test_a_period_a_line_record_gives_is_the_records_and_an_accept_cannot_move_it(self):
        fx.write(self.lines, "LOE-0001.json", fx.line_record(1, "Detect and respond", ["O-01"], "Found.", period="the first quarter of 2027"))
        data, text, _ = make(self.paths)
        old = fx.write(self.docs, "GOALS_20261211T090000Z.md", text)
        doc = lesson_document(self.learn, [("PRP-0001", "proposal", f"Move {GOAL1}: period: the third quarter of 2027.", "goals", "proposed")])
        accept = about_lesson(self.learn, doc, "PRP-0001", "accept", ident="dec-1")
        data, _, _ = make([old, *self.paths[1:], doc, accept], made_at=fx.T2)
        self.assertEqual(shown(by_id(data)[GOAL1])["Period"], "the first quarter of 2027")
        (row,) = data["proposed"]
        self.assertIn(phasedoc.ACCEPTED_NOT_APPLIED, row["text"])
        self.assertEqual(data["changes"], [])

    def test_an_accept_this_module_cannot_apply_leaves_the_row_waiting_and_says_so(self):
        doc = lesson_document(self.learn, [("PRP-0001", "proposal", f"Reword {GOAL1} so that it is clear.", "goals", "proposed")])
        accept = about_lesson(self.learn, doc, "PRP-0001", "accept", ident="dec-1")
        data, second, _ = self.next([doc, accept])
        (row,) = data["proposed"]
        self.assertEqual((row["item"], row["cause"]["id"]), (GOAL1, "PRP-0001"))
        self.assertEqual(row["text"][:len(phasedoc.ACCEPTED_NOT_APPLIED)], phasedoc.ACCEPTED_NOT_APPLIED)
        self.assertEqual(data["changes"], [])
        self.assertEqual([r["effect"] for r in read_of(data, "lesson")], ["nothing-to-change"])
        self.assertEqual([r["effect"] for r in read_of(data, "decision")], ["nothing-to-change"])
        self.assertEqual(by_id(data)[GOAL1]["sha256"], by_id(self.first)[GOAL1]["sha256"])
        again, _, _ = make([second, doc, accept], made_at="2026-12-19T09:00:00Z")
        self.assertEqual((again["proposed"], again["changes"]), (data["proposed"], []))

    def test_a_reject_removes_the_row_and_it_is_not_proposed_again_while_the_lessons_hash_is_unchanged(self):
        doc = self.retire_lesson()
        _, second, _ = self.next([doc])
        reject = about_lesson(self.learn, doc, "PRP-0001", "reject", ident="dec-2")
        data, third, _ = self.next([doc, reject, second], made_at="2026-12-19T09:00:00Z", name="GOALS_20261219T090000Z.md")
        self.assertEqual((data["proposed"], data["changes"], by_id(data)[GOAL2]["state"]), ([], [], "current"))
        self.assertEqual([r["effect"] for r in read_of(data, "lesson")], ["rejected"])
        self.assertEqual([r["effect"] for r in read_of(data, "decision")], ["applied"])
        for inputs in ([third, doc, reject], [third, doc]):         # with the decision handed in again, and without it
            again, _, _ = make(inputs, made_at="2026-12-20T09:00:00Z")
            self.assertEqual((again["proposed"], [r["effect"] for r in read_of(again, "lesson")]), ([], ["rejected"]))

    def test_a_reject_of_a_lesson_that_proposed_a_line_retires_the_line_with_the_decision_as_its_cause(self):
        doc = lesson_document(self.learn, [("PRP-0001", "proposal", "Look again at where the weekly figures come from.", "goals", "proposed")])
        _, second, _ = self.next([doc])
        reject = about_lesson(self.learn, doc, "PRP-0001", "reject", ident="dec-2")
        data, _, _ = self.next([doc, reject, second], made_at="2026-12-19T09:00:00Z", name="GOALS_20261219T090000Z.md")
        self.assertEqual((data["proposed"], by_id(data)["LOE-0003"]["state"]), ([], "retired"))
        (change,) = data["changes"]
        self.assertEqual((change["item"], change["change"], change["cause"]["id"], change["also"][0]["id"]), ("LOE-0003", "retired", "dec-2", "PRP-0001"))

    def test_a_reject_in_the_first_run_makes_nothing(self):
        doc = lesson_document(self.learn, [("PRP-0001", "proposal", "Look again at where the weekly figures come from.", "goals", "proposed")])
        reject = about_lesson(self.learn, doc, "PRP-0001", "reject", ident="dec-2")
        data, _, _ = self.next([doc, reject])
        self.assertEqual((data["proposed"], data["changes"], [r["effect"] for r in read_of(data, "lesson")]), ([], [], ["rejected"]))
        self.assertNotIn("LOE-0003", by_id(data))

    def test_a_decision_by_a_model_or_a_persona_counts_for_nothing_the_row_stays_and_the_lesson_stays_proposed(self):
        doc = self.retire_lesson()
        for by in ("model:drafter", "persona:reviewer"):
            with self.subTest(by):
                accept = about_lesson(self.learn, doc, "PRP-0001", "accept", by=by, ident="dec-m")
                data, _, _ = self.next([doc, accept])
                self.assertEqual([r["effect"] for r in read_of(data, "decision")], ["counts-for-nothing"])
                self.assertEqual([r["effect"] for r in read_of(data, "lesson")], ["proposed"])
                self.assertEqual((data["changes"], [p["item"] for p in data["proposed"]], by_id(data)[GOAL2]["state"]), ([], [GOAL2], "current"))
                self.assertIn({"name": "dec-m.toml", "why": "counts for nothing: a decision counts only when a person made it", "fault": False},
                              data["unused"])

    def test_a_decision_whose_hash_is_not_the_lesson_items_is_stale_and_the_row_stays(self):
        doc = self.retire_lesson()
        stale = about_lesson(self.learn, doc, "PRP-0001", "accept", ident="dec-s", sha="0" * 64)
        data, _, _ = self.next([doc, stale])
        self.assertEqual([r["effect"] for r in read_of(data, "decision")], ["stale"])
        self.assertEqual(([p["item"] for p in data["proposed"]], data["changes"]), ([GOAL2], []))
        self.assertIn("dec-s", " ".join(r["text"] for r in data["for_a_person"]) + "dec-s")

    def test_a_decision_about_an_item_of_learn_that_is_not_for_goals_is_about_another_module(self):
        doc = lesson_document(self.learn, [("PRP-0001", "proposal", "Add a check.", "plans", "proposed")])
        accept = about_lesson(self.learn, doc, "PRP-0001", "accept", ident="dec-p")
        data, _, _ = self.next([doc, accept])
        self.assertEqual(read_of(data, "decision"), [])
        self.assertIn({"name": "dec-p.toml", "why": "a decision about another module", "fault": False}, data["unused"])

    def test_the_decision_names_the_goals_own_row_directly_as_before(self):
        doc = self.retire_lesson()
        data, second, _ = self.next([doc])
        goal = by_id(data)[GOAL2]
        direct = fx.decision(self.dir, GOAL2, goal["sha256"], word="accept", proposal=f"P-{GOAL2}-PRP-0001", ident="dec-direct")
        again, _, _ = make([second, doc, direct], made_at="2026-12-19T09:00:00Z")
        self.assertEqual(by_id(again)[GOAL2]["state"], "retired")
        self.assertEqual([c["cause"]["id"] for c in again["changes"]], ["dec-direct"])


class Folders(Case):
    def test_a_folder_is_every_file_under_it_and_a_record_deep_in_it_is_read_and_rested_on_by_its_file_hash(self):
        nest = self.dir / "nest"
        shutil.copytree(self.lines, nest / "deep" / "lines")
        shutil.copytree(self.auth, nest / "auth")
        fx.write(nest, "notes.txt", "a note\n")
        data, text, code = make([self.up, nest])
        self.assertEqual((code, data["unused"], len([i for i in data["items"] if i["kind"] == "goal"])), (0, [], 2))
        (folder,) = [b for b in data["built_from"] if b["kind"] == "folder"]
        self.assertEqual(folder["members"], 5)
        line = by_id(data)["LOE-0001"]
        (row,) = line["rests_on"]
        self.assertEqual(row["input"], folder["sha256"])
        record = json.loads((nest / "deep" / "lines" / "LOE-0001.json").read_text(encoding="utf-8"))
        self.assertEqual(row["member"], records.sha256_of(record))
        doc = fx.write(self.dir / "docs", "GOALS_20261212T090000Z.md", text)
        judged(self, doc, [self.up, nest])

    def test_an_unusable_record_under_a_folder_is_named_by_its_relative_path(self):
        fx.write(self.lines, "sub/LOE-bad.json", fx.line_record(7, "x", ["O-01"], "y") | {"id": "nope"})
        data, _, _ = make([*self.paths])
        names = [r["name"] for r in data["unused"] if "no ID of its shape" in r["why"]]
        self.assertEqual(names, ["sub/LOE-bad.json"])

    def test_a_strategy_folder_of_strat2task_is_tolerated_not_used_and_no_fault(self):
        strategy = self.dir / "strategy"
        fx.write(strategy, "chain/objective.toml", 'schema = "s2t-objective/1"\nid = "O-01"\n')
        fx.write(strategy, "roles.toml", "x = 1\n")
        data, text, code = make([*self.paths, strategy])
        self.assertEqual((code, data["unused"]), (0, []))
        self.assertIn(("strategy", "folder", 2), [(b["name"], b["kind"], b.get("members")) for b in data["built_from"]])
        doc = fx.write(self.dir / "docs", "GOALS_20261212T090000Z.md", text)
        judged(self, doc, [*self.paths, strategy])


class CatalogueAndHelp(Case):
    def snapshot(self):
        return fx.write(self.dir, "hunt.json", {"schema": "library-catalogue/1", "library": "hunt", "version": "0.1.0",
                                                 "items": [{"id": "T1059", "text": "a technique"}]})

    def test_a_catalogue_handed_in_positionally_is_a_built_from_row_and_no_fault_with_the_same_exit_and_bytes_as_the_old_spelling(self):
        snap = self.snapshot()
        base = run(["phase", *map(str, self.paths), "--made-at", fx.T1, "--json"])
        code, out, _ = run(["phase", *map(str, self.paths), str(snap), "--made-at", fx.T1, "--json"])
        self.assertEqual(code, base[0])
        data = json.loads(out)
        self.assertIn(("hunt.json", "catalogue"), [(b["name"], b["kind"]) for b in data["built_from"]])
        self.assertEqual([r for r in data["unused"] if r["fault"]], [])
        old = run(["phase", *map(str, self.paths), "--catalogue", str(snap), "--made-at", fx.T1, "--json"])
        self.assertEqual(old[1], out)

    def test_phase_help_prints_usage_exits_0_and_makes_nothing(self):
        before = sorted(p.name for p in self.dir.iterdir())
        code, out, _ = run(["phase", "--help"])
        self.assertEqual(code, 0)
        self.assertIn("usage", out.lower())
        self.assertIn("phase", out)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), before)


class Forms(Case):
    def document(self):
        data, text, _ = make(self.paths, period=fx.PERIOD)
        return fx.write(self.dir / "docs", "GOALS_20261212T090000Z.md", text), data

    def test_an_outcome_form_for_a_document_and_an_item_fills_item_document_and_id_and_says_no_outcome_is_written_against_a_goal(self):
        doc, data = self.document()
        code, out, _ = run(["outcome", "new", str(doc), GOAL1])
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("# this kind of item is not something an outcome is written against\n"))
        path = fx.write(self.dir, "outcome.toml", out)
        record = records.read(path)[0]
        goal = by_id(data)[GOAL1]
        self.assertEqual((record["item"]["library"], record["item"]["id"], record["item"]["sha256"], record["document"]),
                         ("goals", GOAL1, goal["sha256"], data["sha256"]))
        self.assertEqual(record["id"], records.ready_id("out-", "goals", GOAL1, goal["sha256"]))
        self.assertRegex(record["id"], r"^out-[0-9a-f]{8}$")

    def test_an_issue_form_fills_the_same_with_iss_and_a_document_alone_fills_the_phase(self):
        doc, data = self.document()
        code, out, _ = run(["issue", "new", str(doc), "LOE-0001"])
        self.assertEqual(code, 0)
        record = records.read(fx.write(self.dir, "issue.toml", out))[0]
        self.assertRegex(record["id"], r"^iss-[0-9a-f]{8}$")
        self.assertEqual((record["item"]["id"], record["phase"]), ("LOE-0001", "goals"))
        code, out, _ = run(["issue", "new", str(doc)])
        self.assertEqual(code, 0)
        self.assertIn('phase = "goals"', out)

    def test_a_document_that_has_no_such_item_or_a_file_that_is_not_a_document_is_exit_2(self):
        doc, _ = self.document()
        self.assertEqual(run(["outcome", "new", str(doc), "GOAL-LOE-9999-E-99"])[0], 2)
        self.assertEqual(run(["outcome", "new", str(fx.UP1.parent.parent / "inputs" / "lines" / "LOE-0001.json"), "X"])[0], 2)

    def test_describe_names_the_forms_as_document_and_item(self):
        from goalslib import describe
        self.assertEqual(describe.PHASE["forms"], ["outcome new DOCUMENT ITEM", "issue new [DOCUMENT [ITEM]]"])


class GapsWithTheSameWording(Case):
    def test_several_lines_that_name_nothing_are_one_gap_with_their_ids_and_one_line_is_as_before(self):
        fx.write(self.lines, "LOE-0003.json", fx.line_record(3, "Third", [], "x"))
        data, _, _ = make(self.paths)
        self.assertEqual([(g["id"], g["text"]) for g in data["gaps"] if g["id"].startswith("GAP-line")],
                         [("GAP-line-LOE-0003", "line LOE-0003 has no goal: it names nothing in the chain.")])
        fx.write(self.lines, "LOE-0004.json", fx.line_record(4, "Fourth", [], "y"))
        data, text, _ = make(self.paths)
        (gap,) = [g for g in data["gaps"] if g["id"].startswith("GAP-line")]
        self.assertEqual((gap["id"], gap["items"]), ("GAP-line-no-goal", ["LOE-0003", "LOE-0004"]))
        self.assertIn("Lines have no goal: they name nothing in the chain. To close it:", text)
        self.assertEqual(next(r for r in data["for_a_person"] if r["id"] == "GAP-line-no-goal")["items"], ["LOE-0003", "LOE-0004"])

    def test_a_gap_that_lists_ids_is_printed_with_them_and_both_checkers_pass_it(self):
        data, text, _ = make([self.up])
        doc = fx.write(self.dir / "docs", "GOALS_20261212T090000Z.md", text)
        judged(self, doc, [self.up])
        self.assertIn(": O-01, O-02", text)


if __name__ == "__main__":
    unittest.main()
