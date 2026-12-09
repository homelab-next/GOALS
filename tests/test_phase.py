"""`goals phase`: the phase spec (docs/phase-spec.md), row by row, and part 17 of the family contract for this module."""
import json
import re
import shutil
import unittest

from goalslib import cli, describe, phase, phasecmd
from goalslib.spine import REGISTRY, phasedoc, records
from . import phase_fixtures as fx
from .support import REPO, run, tmp

T = fx.T1


def make(paths, case=fx.CASE, made_at=T, period=None):
    """(the data, the text, the exit code) of a call in this process."""
    data, text = phasecmd.document([str(p) for p in paths], case, made_at, period)
    return data, text, phasedoc.exit_code(data)


def goals(data, state=None):
    return [i for i in data["items"] if i["kind"] == "goal" and (state is None or i["state"] == state)]


def by_id(data):
    return {i["id"]: i for i in data["items"]}


def shown(item):
    return {r["label"]: r["text"] for r in item.get("shown", [])}


def upstream(path):
    return phasedoc.parse(path)[0]


class Case(unittest.TestCase):
    """The complete first cycle in a folder of its own: the real Strat2Task example, two lines, two authorities, a period."""

    def setUp(self):
        self.dir = tmp(self)
        self.up = fx.UP1
        self.lines, self.auth = fx.lines(self.dir), fx.authorities(self.dir)
        self.paths = [self.up, self.lines, self.auth]

    def chain(self, **kw):
        return fx.chain_document(self.dir, **kw)

    def write_line(self, n, **kw):
        return fx.write(self.lines, f"LOE-{n:04d}.json", fx.line_record(n, **kw))


class Goals(Case):
    def test_one_goal_for_each_effect_a_line_takes_in_and_an_objective_stands_for_its_effects(self):
        data, _, code = make(self.paths, period=fx.PERIOD)
        self.assertEqual(code, 0)
        self.assertEqual([g["id"] for g in goals(data)], ["GOAL-LOE-0001-E-01", "GOAL-LOE-0002-E-02"])
        self.assertEqual([i["id"] for i in data["items"] if i["kind"] == "line"], ["LOE-0001", "LOE-0002"])
        self.assertEqual([i["id"] for i in data["items"] if i["kind"] == "authority"], ["AUT-0001", "AUT-0002"])

    def test_a_line_that_names_an_objective_with_two_effects_gets_a_goal_for_each(self):
        chain = self.chain(objectives=1, effects_each=2)
        fx.write(self.lines, "LOE-0001.json", fx.line_record(1, "One", ["O-01"], "Done."))
        (self.lines / "LOE-0002.json").unlink()
        data, _, _ = make([chain, self.lines, self.auth], period="Q1")
        self.assertEqual([g["id"] for g in goals(data)], ["GOAL-LOE-0001-E-01", "GOAL-LOE-0001-E-02"])
        for g in goals(data):
            self.assertEqual([r["id"] for r in g["rests_on"]], ["E-01" if g["id"].endswith("E-01") else "E-02", "LOE-0001", "O-01",
                                                               "T-01" if g["id"].endswith("E-01") else "T-02"])

    def test_a_goal_rests_on_its_effect_its_objective_and_its_line_and_sits_on_the_line(self):
        data, _, _ = make(self.paths, period=fx.PERIOD)
        goal = by_id(data)["GOAL-LOE-0001-E-01"]
        chain_hash = upstream(self.up)["sha256"]
        rows = {(r["input"], r["id"]) for r in goal["rests_on"]}
        self.assertIn((chain_hash, "E-01"), rows)
        self.assertIn((chain_hash, "O-01"), rows)
        self.assertEqual(goal["group"], "LOE-0001")
        self.assertEqual(sum(1 for r in goal["rests_on"] if r["id"] == "LOE-0001"), 1)

    def test_its_words_are_the_period_and_the_effects_own_statement_and_nothing_is_added(self):
        data, _, _ = make(self.paths, period=fx.PERIOD)
        up = {i["id"]: i for i in upstream(self.up)["items"]}
        goal = by_id(data)["GOAL-LOE-0001-E-01"]
        self.assertEqual(goal["text"], f"By the end of {fx.PERIOD}: {up['E-01']['text']}")
        self.assertEqual(phase.STATEMENT_TEMPLATE, "By the end of {period}: {statement}")

    def test_it_carries_the_measure_of_effectiveness_of_the_effect_with_its_target_copied(self):
        data, _, _ = make(self.paths, period=fx.PERIOD)
        up = {i["id"]: i for i in upstream(self.up)["items"]}
        for gid, eid in (("GOAL-LOE-0001-E-01", "E-01"), ("GOAL-LOE-0002-E-02", "E-02")):
            goal = by_id(data)[gid]
            self.assertEqual(goal["measure"], up[eid]["measure"])
            self.assertEqual(goal["measure"]["kind"], "moe")
            self.assertEqual(shown(goal)["Success"], "count at the weekly check: 0")

    def test_a_goal_carries_what_its_effect_concerns_as_a_sorted_field_and_its_line_as_under(self):
        data, _, _ = make(self.paths, period=fx.PERIOD)
        up = {i["id"]: i for i in upstream(self.up)["items"]}
        for gid, eid, line in (("GOAL-LOE-0001-E-01", "E-01", "LOE-0001"), ("GOAL-LOE-0002-E-02", "E-02", "LOE-0002")):
            goal = by_id(data)[gid]
            tasks = [t for t in up.values() if t["kind"] == "task" and eid in t["under"] and t["state"] == "current"]
            self.assertEqual(goal["concerns"], sorted({*up[eid]["concerns"], *(c for t in tasks for c in t["concerns"])}))
            self.assertEqual((goal["under"], goal["group"]), ([line], line))
        self.assertEqual(by_id(data)["GOAL-LOE-0001-E-01"]["concerns"], ["clear:T1053.005", "hunt:T1053.005", "scheduled-tasks"])
        self.assertEqual(by_id(data)["GOAL-LOE-0002-E-02"]["concerns"], ["harden:M1018", "hunt:T1003.001"])

    def test_nothing_a_neighbour_needs_is_in_detail_and_no_concerns_label_is_shown(self):
        data, _, _ = make(self.paths, period=fx.PERIOD)
        for item in data["items"]:
            self.assertNotIn("detail", item)
            self.assertNotIn("Concerns", shown(item))

    def test_the_parents_and_the_concerns_are_read_from_the_keys_and_a_detail_string_is_not_read(self):
        chain = self.chain(objectives=1, effects_each=1)
        data = upstream(chain)
        for item in data["items"]:
            if item["kind"] == "effect":
                item["detail"] = "up=O-01;concerns=hunt:T9999,words"
                del item["under"]
                del item["concerns"]
        bare = fx.write(self.dir, "S2T_20261210T090000Z.md", phasedoc.render(phasedoc.prepare(data)[0]))
        fx.write(self.lines, "LOE-0001.json", fx.line_record(1, "One", ["O-01"], "Done."))
        (self.lines / "LOE-0002.json").unlink()
        made, _, _ = make([bare, self.lines, self.auth], period="Q1")
        self.assertEqual(goals(made), [])                       # the objective has no effect under it: `up=` was not read
        self.assertIn("line LOE-0001 names O-01, which has no effect", " ".join(g["text"] for g in made["gaps"]))

    def test_the_shown_rows_are_period_rests_on_decides_and_success(self):
        data, _, _ = make(self.paths, period=fx.PERIOD)
        goal = by_id(data)["GOAL-LOE-0001-E-01"]
        self.assertEqual([r["label"] for r in goal["shown"]], ["Period", "Rests on", "Decides", "Success"])
        self.assertEqual(shown(goal)["Period"], fx.PERIOD)
        self.assertEqual(shown(goal)["Rests on"], "E-01, O-01; tasks T-01, T-02, T-05")

    def test_decides_gives_the_roles_an_authority_gives_or_says_no_authority_covers_it(self):
        data, _, _ = make(self.paths, period=fx.PERIOD)
        # the scope of AUT-0002 names the line LOE-0001 only; AUT-0001 says "goals"
        self.assertEqual(shown(by_id(data)["GOAL-LOE-0001-E-01"])["Decides"], "Head of Incident Response; Security Programme Director")
        self.assertEqual(shown(by_id(data)["GOAL-LOE-0002-E-02"])["Decides"], "Security Programme Director")
        data, _, _ = make([self.up, self.lines, self.auth / "AUT-0002.json"], period=fx.PERIOD)
        self.assertEqual(shown(by_id(data)["GOAL-LOE-0002-E-02"])["Decides"], "no authority covers it")
        self.assertEqual(phase.NONE_COVERS, "no authority covers it")

    def test_a_lapsed_or_not_yet_valid_authority_covers_nothing_on_the_day_of_made_at_and_nothing_is_judged_without_one(self):
        fx.write(self.auth, "AUT-0001.json", fx.authority_record(1, "Security Programme Director", [("goals", "approve", "goals")],
                                                                valid_until="2026-06-30"))
        data, _, _ = make(self.paths, period=fx.PERIOD)
        self.assertEqual(shown(by_id(data)["GOAL-LOE-0002-E-02"])["Decides"], "no authority covers it")
        self.assertIn("lapsed", shown(by_id(data)["AUT-0001"])["Valid"])
        data, _, _ = make(self.paths, made_at=None, period=fx.PERIOD)
        self.assertEqual(shown(by_id(data)["GOAL-LOE-0002-E-02"])["Decides"], "Security Programme Director")

    def test_a_line_is_a_row_with_its_goals_directly_under_it_in_the_same_table(self):
        _, text, _ = make(self.paths, period=fx.PERIOD)
        rows = [l for l in text.split("\n") if l.startswith("| LOE-") or l.startswith("| ↳ GOAL-")]
        self.assertEqual([r.split(" |")[0] for r in rows], ["| LOE-0001", "| ↳ GOAL-LOE-0001-E-01", "| LOE-0002", "| ↳ GOAL-LOE-0002-E-02"])

    def test_authorities_are_reference_content_shown_as_a_short_table(self):
        _, text, _ = make(self.paths, period=fx.PERIOD)
        self.assertIn("**authority**", text)
        self.assertRegex(text, r"\| AUT-0001 \| Security Programme Director may decide: .* \| 2026-01-05 to 2027-12-31 \|")

    def test_an_authority_that_decides_nothing_about_goals_is_not_shown(self):
        fx.write(self.auth, "AUT-0003.json", fx.authority_record(3, "Records Owner", [("clear", "approve", "scenario approval")]))
        data, _, code = make(self.paths, period=fx.PERIOD)
        self.assertNotIn("AUT-0003", by_id(data))
        self.assertEqual(code, 0)
        self.assertIn({"name": "AUT-0003.json", "why": "an authority that decides nothing about goals: it is not shown", "fault": False},
                      data["unused"])

    def test_a_proposed_effect_is_not_relied_on_and_an_assumption_says_so_and_a_retired_one_gives_no_goal(self):
        chain = self.chain(objectives=2, effects_each=1, proposed=("E-01",), retired=("E-02",))
        data, _, _ = make([chain, self.lines, self.auth], period="Q1")
        self.assertEqual(goals(data), [])
        text = " ".join(g["text"] for g in data["gaps"])
        self.assertIn("E-02, which is retired in the chain", text)
        said = next(a for a in data["assumptions"] if a["id"] == "ASM-upstream-proposed")
        self.assertIn("E-01", said["text"])
        self.assertIn("no goal rests on it", said["text"])

    def test_a_goal_is_made_from_an_effect_once_a_person_confirmed_it(self):
        proposed = self.chain(objectives=1, effects_each=1, proposed=("E-01",))
        fx.write(self.lines, "LOE-0001.json", fx.line_record(1, "One", ["E-01"], "Done."))
        (self.lines / "LOE-0002.json").unlink()
        self.assertEqual(goals(make([proposed, self.lines, self.auth], period="Q1")[0]), [])
        confirmed = self.chain(objectives=1, effects_each=1, name="S2T_20261211T090000Z.md", made_at="2026-12-11T09:00:00Z")
        data, _, _ = make([confirmed, self.lines, self.auth], period="Q1")
        self.assertEqual([g["id"] for g in goals(data)], ["GOAL-LOE-0001-E-01"])
        self.assertNotIn("ASM-upstream-proposed", {a["id"] for a in data["assumptions"]})


class Gaps(Case):
    def test_the_complete_case_has_no_gap_and_no_assumption_about_lines_or_the_period(self):
        data, _, code = make(self.paths, period=fx.PERIOD)
        self.assertEqual((code, data["gaps"]), (0, []))
        self.assertNotIn("ASM-period", {a["id"] for a in data["assumptions"]})

    def test_the_period_may_live_in_the_line_records(self):
        for n in (1, 2):
            rec = json.loads((self.lines / f"LOE-000{n}.json").read_text())
            fx.write(self.lines, f"LOE-000{n}.json", {**rec, "period": "2027"})
        data, _, _ = make(self.paths)
        self.assertEqual((data["gaps"], [a["id"] for a in data["assumptions"] if a["id"] == "ASM-period"]), ([], []))
        self.assertEqual(shown(by_id(data)["GOAL-LOE-0001-E-01"])["Period"], "2027")

    def test_lines_and_no_period_is_an_assumption_stated_and_the_goals_say_the_period_is_not_given(self):
        data, _, code = make(self.paths)
        self.assertEqual(code, 0)
        self.assertIn("ASM-period", {a["id"] for a in data["assumptions"]})
        self.assertIn("no period was given", next(a["text"] for a in data["assumptions"] if a["id"] == "ASM-period"))
        self.assertEqual(by_id(data)["GOAL-LOE-0001-E-01"]["text"].split(":")[0], "By the end of the period (not given)")

    def test_plug_and_play_only_the_chain_every_objective_is_a_gap_under_no_goal_and_exit_0(self):
        data, text, code = make([self.up])
        self.assertEqual(code, 0)
        (gap,) = [g for g in data["gaps"] if g["id"].startswith("GAP-under")]
        self.assertEqual((gap["id"], gap["text"], gap["items"]), ("GAP-under-no-goal", "Objectives of the chain are under no goal.", ["O-01", "O-02"]))
        self.assertIn("Objectives of the chain are under no goal. To close it: name each, or one of its effects, in the takes_in of a line: O-01, O-02", text)
        self.assertEqual(next(r for r in data["for_a_person"] if r["id"] == "GAP-under-no-goal")["items"], ["O-01", "O-02"])
        self.assertIn("GAP-no-lines", {g["id"] for g in data["gaps"]})
        self.assertEqual(goals(data), [])

    def test_handed_nothing_it_says_what_it_needs_and_exits_0(self):
        data, text, code = make([])
        self.assertEqual(code, 0)
        self.assertEqual(data["headline"], "Nothing was handed in: it says what it needs.")
        self.assertEqual([g["id"] for g in data["gaps"]], ["GAP-input"])
        code, out, err = run(["phase"])
        self.assertEqual(code, 0)
        self.assertIn("Nothing was handed in", out)

    def test_lines_and_authorities_without_the_chain_say_the_chain_is_missing(self):
        data, _, code = make([self.lines, self.auth])
        self.assertEqual(code, 0)
        self.assertIn("GAP-no-chain", {g["id"] for g in data["gaps"]})
        self.assertEqual(next(g["for"] for g in data["gaps"] if g["id"] == "GAP-no-chain"), "s2t")

    def test_a_line_that_names_nothing_in_the_chain_is_a_gap_with_what_would_close_it(self):
        fx.write(self.lines, "LOE-0003.json", fx.line_record(3, "Empty", [], "Nothing."))
        data, _, _ = make(self.paths, period=fx.PERIOD)
        gap = next(g for g in data["gaps"] if g["id"] == "GAP-line-LOE-0003")
        self.assertEqual(gap["text"], "line LOE-0003 has no goal: it names nothing in the chain.")
        self.assertIn("takes_in", gap["closes"])
        self.assertIn("GAP-line-LOE-0003", {r["id"] for r in data["for_a_person"]})

    def test_a_line_that_names_what_the_chain_does_not_hold_is_a_gap_and_makes_no_goal(self):
        fx.write(self.lines, "LOE-0003.json", fx.line_record(3, "Wrong", ["E-99"], "Nothing."))
        data, _, _ = make(self.paths, period=fx.PERIOD)
        self.assertEqual(len(goals(data)), 2)
        self.assertEqual(next(g["text"] for g in data["gaps"] if g["id"] == "GAP-line-names-LOE-0003"),
                         "line LOE-0003 names E-99, which the chain does not hold.")

    def test_an_objective_of_the_chain_under_no_line_is_a_gap(self):
        (self.lines / "LOE-0002.json").unlink()
        data, _, _ = make(self.paths, period=fx.PERIOD)
        self.assertEqual([g["id"] for g in data["gaps"]], ["GAP-under-no-goal-O-02"])
        self.assertEqual(data["gaps"][0]["text"], "objective O-02 of the chain is under no goal.")

    def test_goals_no_authority_covers_are_one_gap_and_no_authority_at_all_is_another(self):
        data, _, _ = make([self.up, self.lines], period=fx.PERIOD)
        self.assertEqual([g["id"] for g in data["gaps"]], ["GAP-no-authority"])
        data, _, _ = make([self.up, self.lines, self.auth / "AUT-0002.json"], period=fx.PERIOD)
        gap = next(g for g in data["gaps"] if g["id"] == "GAP-no-cover")
        self.assertIn("1 goal no authority covers: GOAL-LOE-0002-E-02", gap["text"])

    def test_a_goal_whose_effect_has_no_measure_is_a_gap_for_the_chain_and_no_target_is_never_made_up(self):
        chain = self.chain(objectives=2, effects_each=1, without_measure=("E-01",))
        data, _, _ = make([chain, self.lines, self.auth], period="Q1")
        gap = next(g for g in data["gaps"] if g["id"] == "GAP-no-measure")
        self.assertEqual(gap["for"], "s2t")
        self.assertIn("so nothing can show they were reached", gap["text"])
        self.assertNotIn("measure", by_id(data)["GOAL-LOE-0001-E-01"])
        self.assertNotIn("Success", shown(by_id(data)["GOAL-LOE-0001-E-01"]))

    def test_a_measure_with_no_target_is_a_gap_and_a_decimal_target_is_carried_in_words(self):
        chain = self.chain(objectives=2, effects_each=1, target=None)
        data, _, _ = make([chain, self.lines, self.auth], period="Q1")
        self.assertIn("GAP-no-target", {g["id"] for g in data["gaps"]})
        self.assertEqual(shown(by_id(data)["GOAL-LOE-0001-E-01"])["Success"], "count at the weekly check: no target stated")

    def test_what_a_goal_concerns_is_checked_against_a_handed_in_catalogue_snapshot(self):
        snap = fx.write(self.dir, "hunt.json", {"schema": "library-catalogue/1", "library": "hunt", "version": "1", "items":
                                                [{"id": "T1053.005"}, {"id": "T1003.001"}]})
        data, _, _ = make([*self.paths, snap], period=fx.PERIOD)
        self.assertEqual(data["gaps"], [])
        snap = fx.write(self.dir, "hunt.json", {"schema": "library-catalogue/1", "library": "hunt", "version": "1", "items": [{"id": "T1053.005"}]})
        data, _, _ = make([*self.paths, snap], period=fx.PERIOD)
        self.assertEqual([g["id"] for g in data["gaps"]], ["GAP-concerns"])


class OwnersText(Case):
    def setUp(self):
        super().setUp()
        self.text = fx.owner_text(self.dir)

    def test_a_line_of_text_becomes_a_line_only_through_a_proposal_a_person_took(self):
        data, _, code = make([self.up, *self.text])
        self.assertEqual(code, 0)
        by = by_id(data)
        self.assertEqual((by["LOE-0001"]["state"], by["LOE-0002"]["state"]), ("current", "proposed"))
        self.assertEqual(by["LOE-0001"]["text"], "Find and remove persistence on workstations.")
        self.assertEqual([p["id"] for p in data["proposed"]], ["LOE-0002"])
        self.assertEqual(data["changes"], [])
        self.assertIn("LOE-0002", {r["id"] for r in data["for_a_person"]})

    def test_the_degraded_case_has_gaps_and_a_waiting_proposal_and_no_goal(self):
        data, _, _ = make([self.up, *self.text])
        ids = {g["id"] for g in data["gaps"]}
        self.assertTrue({"GAP-line-LOE-0001", "GAP-under-no-goal"} <= ids)
        self.assertEqual(next(g["items"] for g in data["gaps"] if g["id"] == "GAP-under-no-goal"), ["O-01", "O-02"])
        self.assertEqual(goals(data), [])
        self.assertIn("ASM-period", {a["id"] for a in data["assumptions"]})

    def test_the_lines_nobody_turned_into_anything_are_one_gap_with_the_count(self):
        data, _, _ = make([self.up, self.text[0]])
        gap = next(g for g in data["gaps"] if g["id"].startswith("GAP-lines-"))
        self.assertTrue(gap["text"].startswith("2 lines of lines.txt were not turned into a line or a period"))

    def test_a_model_cannot_take_a_proposal_and_an_edit_elsewhere_in_the_file_moves_nothing(self):
        fx.write(self.dir / "owner", "proposal-2.toml", (self.dir / "owner" / "proposal-2.toml").read_text() + 'taken_by = "model:drafter"\n')
        # a taken_by that is no person's is read as untaken
        text = fx.write(self.dir / "owner", "lines.txt", "A new first line.\n" + (self.dir / "owner" / "lines.txt").read_text())
        data, _, _ = make([self.up, *self.text])
        self.assertEqual(by_id(data)["LOE-0002"]["state"], "proposed")
        data, _, _ = make([self.up, *self.text])
        self.assertEqual(by_id(data)["LOE-0001"]["state"], "current")

    def test_a_line_gone_from_the_file_handed_in_again_retires_it_and_not_handed_in_again_keeps_it(self):
        first, _, _ = make([self.up, *self.text])
        old = fx.write(self.dir / "docs", "GOALS_20261211T090000Z.md", phasedoc.render(first))
        (self.dir / "owner" / "lines.txt").write_text("Keep standard accounts away from the credential store.\n")
        data, _, _ = make([old, self.up, *self.text], made_at=fx.T2)
        self.assertEqual(by_id(data)["LOE-0001"]["state"], "retired")
        self.assertEqual(data["changes"], [{"item": "LOE-0001", "change": "retired",
                                            "cause": {"id": next(r["id"] for r in by_id(first)["LOE-0001"]["rests_on"]), "input":
                                                      next(b["sha256"] for b in data["built_from"] if b["name"] == "lines.txt"),
                                                      "kind": "owner-line", "name": "lines.txt"}}])
        data, _, _ = make([old, self.up], made_at=fx.T2)
        self.assertEqual(by_id(data)["LOE-0001"]["state"], "current")
        self.assertEqual(data["changes"], [])

    def test_a_proposal_for_anything_but_a_line_is_set_aside_no_goal_and_no_period_is_made_from_text(self):
        body = ['schema = "phase-proposal/1"', 'id = "prop-goal"', 'by = "person:a.rivera"', 'taken_by = "person:a.rivera"', "",
                "[source]", 'file = "lines.txt"', 'text = "Find and remove persistence on workstations."', "", "[becomes]",
                'library = "goals"', 'kind = "authority"', 'text = "Somebody may decide."']
        fx.write(self.dir / "owner", "other.toml", "\n".join(body) + "\n")
        data, _, code = make([self.up, *self.text, self.dir / "owner" / "other.toml"])
        self.assertEqual(goals(data), [])
        self.assertEqual(code, 0)
        self.assertIn("other.toml", {r["name"] for r in data["unused"]})


class TasksUnderTheEffect(Case):
    """The seam PLANS found: a goal's `concerns` is the effect's own and those of every task under the effect that is `current`."""

    def one_line(self, **kw):
        chain = self.chain(objectives=1, effects_each=1, **kw)
        fx.write(self.lines, "LOE-0001.json", fx.line_record(1, "One", ["O-01"], "Done."))
        (self.lines / "LOE-0002.json").unlink(missing_ok=True)
        data, _, _ = make([chain, self.lines, self.auth], period="Q1")
        return chain, data, by_id(data)["GOAL-LOE-0001-E-01"]

    def test_the_concerns_are_the_sorted_union_of_the_effects_and_its_current_tasks(self):
        _, _, goal = self.one_line(task_concerns={"T-01": ["clear:T1053.005", "hunt:T1001.001", "reporting"]})
        self.assertEqual(goal["concerns"], ["clear:T1053.005", "hunt:T1001.001", "reporting", "workstations"])
        self.assertEqual([r["id"] for r in goal["rests_on"] if r["id"].startswith("T-")], ["T-01"])

    def test_a_proposed_task_is_not_relied_on_and_an_assumption_says_so_and_a_retired_task_is_left_out(self):
        for state in ("proposed", "retired"):
            with self.subTest(state):
                _, data, goal = self.one_line(task_state={"T-01": state}, task_concerns={"T-01": ["clear:T1053.005"]})
                self.assertEqual(goal["concerns"], ["hunt:T1001.001", "workstations"])
                self.assertEqual([r["id"] for r in goal["rests_on"] if r["id"].startswith("T-")], [])
                self.assertEqual("ASM-task-proposed" in {a["id"] for a in data["assumptions"]}, state == "proposed")
                self.assertNotIn("tasks", shown(goal)["Rests on"])

    def test_the_assumption_for_a_proposed_task_names_it_and_says_what_closes_it(self):
        _, data, _ = self.one_line(task_state={"T-01": "proposed"})
        row = next(a for a in data["assumptions"] if a["id"] == "ASM-task-proposed")
        self.assertIn("T-01", row["text"])
        self.assertIn("not relied on", row["text"])

    def test_a_task_that_concerns_something_new_changes_the_goal_and_the_cause_is_the_task(self):
        chain, first, goal = self.one_line()
        old = fx.write(self.dir / "docs", "GOALS_20261212T090000Z.md", phasedoc.render(phasedoc.prepare(first)[0]))
        newer = self.chain(objectives=1, effects_each=1, name="S2T_20261217T090000Z.md", made_at="2026-12-17T09:00:00Z",
                           task_concerns={"T-01": ["clear:T1053.005"]})
        data, _, _ = make([old, newer, self.lines, self.auth], made_at=fx.T2, period="Q1")
        (change,) = data["changes"]
        self.assertEqual((change["item"], change["change"], change["cause"]["kind"], change["cause"]["id"]),
                         ("GOAL-LOE-0001-E-01", "changed", "upstream-item", "T-01"))
        self.assertEqual(by_id(data)["GOAL-LOE-0001-E-01"]["concerns"], ["clear:T1053.005", "hunt:T1001.001", "workstations"])

    def test_the_concerns_are_one_token_each_split_at_the_first_colon_and_others_are_left_out_and_said(self):
        _, data, goal = self.one_line(task_concerns={"T-01": ["clear:T1053.005:sub", "two words", "dotted.word", "under_score", "plain-word"]})
        self.assertEqual(goal["concerns"], ["clear:T1053.005:sub", "hunt:T1001.001", "plain-word", "workstations"])
        self.assertIn("ASM-concerns-dropped", {a["id"] for a in data["assumptions"]})
        gone = next(a for a in data["assumptions"] if a["id"] == "ASM-concerns-dropped")
        self.assertIn("3 entries", gone["text"])

    def test_every_concern_passes_the_contracts_own_shape(self):
        _, _, goal = self.one_line(task_concerns={"T-01": ["clear:T1053.005:sub", "plain-word"]})
        for entry in goal["concerns"]:
            self.assertTrue(phasedoc.CONCERN_WORD.fullmatch(entry) or phasedoc.CONCERN_REF.fullmatch(entry), entry)

    def test_a_task_under_another_effect_adds_nothing_to_this_one(self):
        chain = self.chain(objectives=1, effects_each=2, task_concerns={"T-02": ["clear:T9999"]})
        fx.write(self.lines, "LOE-0001.json", fx.line_record(1, "One", ["O-01"], "Done."))
        (self.lines / "LOE-0002.json").unlink()
        data, _, _ = make([chain, self.lines, self.auth], period="Q1")
        self.assertNotIn("clear:T9999", by_id(data)["GOAL-LOE-0001-E-01"]["concerns"])
        self.assertIn("clear:T9999", by_id(data)["GOAL-LOE-0001-E-02"]["concerns"])

    def test_the_goals_rest_on_the_tasks_so_a_later_module_can_read_each_tasks_own_concerns_and_role(self):
        data, _, _ = make(self.paths, period=fx.PERIOD)
        up = upstream(self.up)
        tasks = {i["id"]: i for i in up["items"] if i["kind"] == "task"}
        rows = {(r["input"], r["id"]) for r in by_id(data)["GOAL-LOE-0001-E-01"]["rests_on"]}
        for tid in ("T-01", "T-02", "T-05"):
            self.assertIn((up["sha256"], tid), rows)
            self.assertIn("Role", {r["label"] for r in tasks[tid]["shown"]})
        self.assertNotIn("detail", by_id(data)["GOAL-LOE-0001-E-01"])


class Members(Case):
    def test_a_record_in_a_folder_is_rested_on_by_the_folder_and_its_own_hash(self):
        data, _, _ = make(self.paths, period=fx.PERIOD)
        folders = {b["name"]: b["sha256"] for b in data["built_from"] if b["kind"] == "folder"}
        loaded = phasedoc_inputs().read_all([self.lines, self.auth])
        members = {c.sha256 for it in loaded.items for c in it.children}
        line = next(r for r in by_id(data)["LOE-0001"]["rests_on"])
        self.assertEqual((line["input"], line["id"]), (folders["lines"], "LOE-0001"))
        self.assertIn(line["member"], members)
        for item in (by_id(data)["AUT-0001"], by_id(data)["GOAL-LOE-0001-E-01"]):
            for row in item["rests_on"]:
                self.assertEqual("member" in row, row["id"].startswith(("LOE-", "AUT-")), row)

    def test_a_record_handed_in_by_itself_has_no_member(self):
        data, _, _ = make([self.up, self.lines / "LOE-0001.json", self.auth / "AUT-0001.json"], period=fx.PERIOD)
        for item in data["items"]:
            for row in item["rests_on"]:
                self.assertNotIn("member", row)

    def test_a_change_of_one_record_of_the_folder_moves_only_what_rests_on_it(self):
        first, _, _ = make(self.paths, period=fx.PERIOD)
        rec = json.loads((self.lines / "LOE-0001.json").read_text())
        fx.write(self.lines, "LOE-0001.json", {**rec, "period": "the second quarter of 2027"})
        again, _, _ = make(self.paths, period=fx.PERIOD)
        line = lambda d, i: next(r for r in by_id(d)[i]["rests_on"] if r["id"].startswith("LOE-"))
        self.assertNotEqual(line(first, "LOE-0001")["member"], line(again, "LOE-0001")["member"])
        self.assertEqual(line(first, "LOE-0002")["member"], line(again, "LOE-0002")["member"])


def phasedoc_inputs():
    from goalslib.spine import inputs
    return inputs


class Measures(Case):
    def test_a_measure_with_no_kind_is_no_measure_for_a_goal_and_a_gap_says_what_would_close_it(self):
        chain = self.chain(objectives=2, effects_each=1, no_kind=("E-01",))
        data, _, _ = make([chain, self.lines, self.auth], period="Q1")
        goal = by_id(data)["GOAL-LOE-0001-E-01"]
        self.assertNotIn("measure", goal)
        gaps = {g["id"]: g for g in data["gaps"]}
        self.assertIn("does not say whether it measures performance or effectiveness", gaps["GAP-measure-kind"]["text"])
        self.assertIn("GOAL-LOE-0001-E-01", gaps["GAP-measure-kind"]["text"])
        self.assertTrue(gaps["GAP-measure-kind"]["closes"])
        self.assertNotIn("GAP-no-measure", gaps)                    # not also counted as an effect with no measure at all


class Cycles(Case):
    def first(self, **kw):
        data, text, _ = make(self.paths, period=fx.PERIOD, **kw)
        path = fx.write(self.dir / "docs", "GOALS_20261212T090000Z.md", text)
        return data, path

    def test_a_goal_id_is_derived_from_its_line_and_its_effect_and_stays_the_same_across_cycles(self):
        first, old = self.first()
        second, _, _ = make([old, fx.UP2], made_at=fx.T2)
        self.assertEqual([g["id"] for g in goals(first)], [g["id"] for g in goals(second)])
        self.assertTrue(all(re.fullmatch(r"GOAL-LOE-[0-9]{4,}-[OE]-[0-9]{2,}", g["id"]) for g in goals(second)))
        self.assertIn("same_thing", describe.PHASE)

    def test_handed_its_own_document_and_nothing_new_it_changes_nothing_and_says_so(self):
        first, old = self.first()
        data, text, code = make([old], made_at=fx.T2)
        self.assertEqual((code, data["changes"], data["proposed"]), (0, [], []))
        self.assertIn("Nothing changed since GOALS_20261212T090000Z.md.", text)
        self.assertEqual({i["id"]: i["sha256"] for i in data["items"]}, {i["id"]: i["sha256"] for i in first["items"]})
        self.assertEqual(data["revised_from"], {"name": old.name, "sha256": first["sha256"]})

    def test_the_second_strat2task_document_with_a_task_retired_changes_the_one_goal_the_task_stood_under(self):
        first, old = self.first()
        data, _, code = make([old, fx.UP2], made_at=fx.T2)
        self.assertEqual(code, 0)
        # T-05 is retired: its concerns were also the effect's own; the refreshed Strat2Task document also stops relying on T-04
        self.assertEqual([(c["item"], c["change"], c["cause"]["kind"], c["cause"]["id"]) for c in data["changes"]],
                         [("GOAL-LOE-0001-E-01", "changed", "upstream-item", "T-05"), ("GOAL-LOE-0002-E-02", "changed", "upstream-item", "T-04")])
        was, now = by_id(first)["GOAL-LOE-0001-E-01"], by_id(data)["GOAL-LOE-0001-E-01"]
        self.assertEqual(now["concerns"], was["concerns"])
        self.assertEqual([r["id"] for r in was["rests_on"] if r["id"].startswith("T-")], ["T-01", "T-02", "T-05"])
        self.assertEqual([r["id"] for r in now["rests_on"] if r["id"].startswith("T-")], ["T-01", "T-02"])
        self.assertEqual(shown(now)["Rests on"], "E-01, O-01; tasks T-01, T-02")
        self.assertEqual(shown(by_id(data)["GOAL-LOE-0002-E-02"])["Rests on"], "E-02, O-02; tasks T-03")
        up2 = upstream(fx.UP2)["sha256"]
        self.assertTrue(all(any(r["input"] == up2 for r in g["rests_on"]) for g in goals(data)))     # re-pointed to the new document

    def test_a_period_moving_is_a_change_not_a_new_goal_and_its_cause_is_the_owners_record(self):
        first, old = self.first()
        rec = json.loads((self.lines / "LOE-0001.json").read_text())
        fx.write(self.lines, "LOE-0001.json", {**rec, "period": "the second quarter of 2027"})
        data, _, _ = make([old, self.up, self.lines, self.auth], made_at=fx.T2, period=fx.PERIOD)
        changed = {c["item"]: c for c in data["changes"]}
        self.assertEqual(sorted(changed), ["GOAL-LOE-0001-E-01", "LOE-0001"])
        for item in changed.values():
            self.assertEqual((item["change"], item["cause"]["kind"], item["cause"]["id"]), ("changed", "record", "LOE-0001"))
        self.assertEqual([g["id"] for g in goals(data)], [g["id"] for g in goals(first)])
        self.assertEqual(shown(by_id(data)["GOAL-LOE-0001-E-01"])["Period"], "the second quarter of 2027")

    def test_the_period_given_is_an_argument_recorded_in_the_data_and_the_cause_of_a_change_it_alone_made(self):
        first, old = self.first()
        self.assertEqual(first["arguments"], {"period": fx.PERIOD})
        data, text, code = make([old, self.up, self.lines, self.auth], made_at=fx.T2, period="the second quarter of 2027")
        self.assertEqual(code, 0)
        self.assertEqual(data["arguments"], {"period": "the second quarter of 2027"})
        self.assertEqual(sorted(c["item"] for c in data["changes"]), ["GOAL-LOE-0001-E-01", "GOAL-LOE-0002-E-02", "LOE-0001", "LOE-0002"])
        for change in data["changes"]:
            self.assertEqual((change["change"], change["cause"]), ("changed", {"kind": "argument", "name": "period"}))
        self.assertEqual(shown(by_id(data)["GOAL-LOE-0001-E-01"])["Period"], "the second quarter of 2027")
        self.assertNotIn("GAP-period-kept", {g["id"] for g in data["gaps"]})
        self.assertIn("Arguments: period: the second quarter of 2027.", text)

    def test_no_period_given_again_keeps_the_period_the_items_had_and_records_no_argument(self):
        first, old = self.first()
        data, _, _ = make([old, self.up, self.lines, self.auth], made_at=fx.T2)
        self.assertNotIn("arguments", data)
        self.assertEqual(data["changes"], [])
        self.assertEqual(shown(by_id(data)["GOAL-LOE-0001-E-01"])["Period"], fx.PERIOD)

    def test_a_period_from_a_line_record_is_not_an_argument_even_where_one_is_given(self):
        for n in (1, 2):
            rec = json.loads((self.lines / f"LOE-000{n}.json").read_text())
            fx.write(self.lines, f"LOE-000{n}.json", {**rec, "period": "the second quarter of 2027"})
        data, _, _ = make(self.paths, period=fx.PERIOD)
        self.assertNotIn("arguments", data)

    def test_a_change_with_two_causes_has_the_first_as_cause_and_the_other_in_also(self):
        chain = self.chain(objectives=2, effects_each=1)
        first, _, _ = make([chain, self.lines, self.auth], period="Q1")
        old = fx.write(self.dir / "docs", "GOALS_20261212T090000Z.md", phasedoc.render(first))
        chain2 = fx.chain_document(self.dir, name="S2T_20261217T090000Z.md", made_at="2026-12-17T09:00:00Z",
                                   statement=lambda e: "Effect 1 holds on every workstation, new wording." if e == "E-01" else "Effect 2 holds on every workstation.")
        data, _, _ = make([old, chain2, self.lines, self.auth], made_at=fx.T2, period="Q2")
        change = next(c for c in data["changes"] if c["item"] == "GOAL-LOE-0001-E-01")
        self.assertEqual((change["cause"]["kind"], change["cause"]["id"]), ("upstream-item", "E-01"))
        self.assertEqual(change["also"], [{"kind": "argument", "name": "period"}])
        other = next(c for c in data["changes"] if c["item"] == "GOAL-LOE-0002-E-02")
        self.assertNotIn("also", other)

    def test_an_upstream_effect_whose_statement_changed_changes_the_goal_with_that_item_as_the_cause(self):
        chain = self.chain(objectives=2, effects_each=1)
        first, _, _ = make([chain, self.lines, self.auth], period="Q1")
        old = fx.write(self.dir / "docs", "GOALS_20261212T090000Z.md", phasedoc.render(first))
        chain2 = fx.chain_document(self.dir, name="S2T_20261217T090000Z.md", made_at="2026-12-17T09:00:00Z",
                                   statement=lambda e: "Effect 1 holds on every workstation, new wording." if e == "E-01" else "Effect 2 holds on every workstation.")
        data, _, _ = make([old, chain2, self.lines, self.auth], made_at=fx.T2, period="Q1")
        self.assertEqual([(c["item"], c["change"], c["cause"]["kind"], c["cause"]["id"]) for c in data["changes"]],
                         [("GOAL-LOE-0001-E-01", "changed", "upstream-item", "E-01")])
        self.assertIn("new wording", by_id(data)["GOAL-LOE-0001-E-01"]["text"])

    def test_an_upstream_item_retired_is_proposed_for_retirement_and_a_person_decides(self):
        chain = self.chain(objectives=2, effects_each=1)
        first, _, _ = make([chain, self.lines, self.auth], period="Q1")
        old = fx.write(self.dir / "docs", "GOALS_20261212T090000Z.md", phasedoc.render(first))
        chain2 = fx.chain_document(self.dir, name="S2T_20261217T090000Z.md", made_at="2026-12-17T09:00:00Z", retired=("E-01",))
        data, text, code = make([old, chain2, self.lines, self.auth], made_at=fx.T2, period="Q1")
        self.assertEqual((code, data["changes"]), (0, []))
        self.assertEqual(by_id(data)["GOAL-LOE-0001-E-01"]["state"], "current")
        row = data["proposed"][0]
        self.assertEqual((row["id"], row["item"], row["change"], row["cause"]["kind"], row["cause"]["id"]),
                         ("P-RET-GOAL-LOE-0001-E-01", "GOAL-LOE-0001-E-01", "retired", "upstream-item", "E-01"))
        self.assertIn("P-RET-GOAL-LOE-0001-E-01", {r["id"] for r in data["for_a_person"]})
        sha = by_id(data)["GOAL-LOE-0001-E-01"]["sha256"]
        dec = fx.decision(self.dir, "GOAL-LOE-0001-E-01", sha, word="accept", reason=None, proposal="P-RET-GOAL-LOE-0001-E-01")
        again, _, _ = make([old, chain2, self.lines, self.auth, dec], made_at=fx.T2, period="Q1")
        self.assertEqual(by_id(again)["GOAL-LOE-0001-E-01"]["state"], "retired")
        self.assertEqual(again["changes"][0]["cause"]["kind"], "decision")
        self.assertEqual(again["proposed"], [])

    def test_a_line_that_no_longer_names_an_effect_retires_its_goal_with_the_line_record_as_the_cause(self):
        first, old = self.first()
        fx.write(self.lines, "LOE-0002.json", fx.line_record(2, "Reduce the attack surface", [], "Nothing."))
        data, _, _ = make([old, self.up, self.lines, self.auth], made_at=fx.T2, period=fx.PERIOD)
        change = next(c for c in data["changes"] if c["item"] == "GOAL-LOE-0002-E-02")
        self.assertEqual((change["change"], change["cause"]["kind"], change["cause"]["id"]), ("retired", "record", "LOE-0002"))
        self.assertEqual(by_id(data)["GOAL-LOE-0002-E-02"]["state"], "retired")

    def test_a_retired_goal_never_returns_even_if_a_line_names_its_effect_again(self):
        first, old = self.first()
        fx.write(self.lines, "LOE-0002.json", fx.line_record(2, "Reduce the attack surface", [], "Nothing."))
        second, _, _ = make([old, self.up, self.lines, self.auth], made_at=fx.T2, period=fx.PERIOD)
        old2 = fx.write(self.dir / "docs", "GOALS_20261218T090000Z.md", phasedoc.render(second))
        fx.write(self.lines, "LOE-0002.json", fx.line_record(2, "Reduce the attack surface", ["E-02"], "Again."))
        third, _, _ = make([old2, self.up, self.lines, self.auth], made_at="2026-12-20T09:00:00Z", period=fx.PERIOD)
        self.assertEqual(by_id(third)["GOAL-LOE-0002-E-02"]["state"], "retired")
        self.assertIn("GAP-retired-named", {g["id"] for g in third["gaps"]})

    def test_a_replaced_line_retires_with_its_goals_and_the_new_line_makes_new_goals(self):
        first, old = self.first()
        fx.write(self.lines, "LOE-0003.json", fx.line_record(3, "Reduce the attack surface, again", ["E-02"], "Better.", replaces="LOE-0002"))
        data, _, _ = make([old, self.up, self.lines, self.auth], made_at=fx.T2, period=fx.PERIOD)
        by = by_id(data)
        self.assertEqual((by["LOE-0002"]["state"], by["GOAL-LOE-0002-E-02"]["state"], by["GOAL-LOE-0003-E-02"]["state"]),
                         ("retired", "retired", "current"))

    def test_an_authority_lapsing_changes_the_decides_of_a_goal_with_the_authority_record_as_the_cause(self):
        first, old = self.first()
        fx.write(self.auth, "AUT-0001.json", fx.authority_record(1, "Security Programme Director", [("goals", "approve", "goals")],
                                                                valid_until="2026-12-01"))
        data, _, _ = make([old, self.up, self.lines, self.auth], made_at=fx.T2, period=fx.PERIOD)
        change = next(c for c in data["changes"] if c["item"] == "GOAL-LOE-0002-E-02")
        self.assertEqual((change["cause"]["kind"], change["cause"]["id"]), ("record", "AUT-0001"))
        self.assertEqual(shown(by_id(data)["GOAL-LOE-0002-E-02"])["Decides"], "no authority covers it")

    def test_the_chain_not_handed_in_again_keeps_the_goals_and_the_gap_says_they_could_not_be_rechecked(self):
        first, old = self.first()
        data, _, _ = make([old, self.lines, self.auth], made_at=fx.T2)
        self.assertEqual((data["changes"], len(goals(data, "current"))), ([], 2))
        self.assertIn("GAP-no-chain", {g["id"] for g in data["gaps"]})

    def test_a_decision_stays_set_without_being_handed_in_again(self):
        first, old = self.first()
        dec = fx.decision(self.dir, "GOAL-LOE-0002-E-02", by_id(first)["GOAL-LOE-0002-E-02"]["sha256"])
        second, _, _ = make([old, self.up, self.lines, self.auth, dec], made_at=fx.T2, period=fx.PERIOD)
        self.assertEqual(by_id(second)["GOAL-LOE-0002-E-02"]["state"], "retired")
        old2 = fx.write(self.dir / "docs", "GOALS_20261218T090000Z.md", phasedoc.render(second))
        third, _, _ = make([old2], made_at="2026-12-20T09:00:00Z")
        self.assertEqual((by_id(third)["GOAL-LOE-0002-E-02"]["state"], third["changes"]), ("retired", []))

    def test_a_stale_decision_waits_for_a_person_and_a_models_counts_for_nothing(self):
        first, old = self.first()
        dec = fx.decision(self.dir, "GOAL-LOE-0002-E-02", "0" * 64, name="stale.toml")
        data, _, code = make([old, dec], made_at=fx.T2)
        self.assertEqual(data["read"][0]["effect"], "stale")
        self.assertEqual(data["for_a_person"][0]["text"], phasedoc.STALE)
        model = fx.decision(self.dir, "GOAL-LOE-0002-E-02", by_id(first)["GOAL-LOE-0002-E-02"]["sha256"], by="model:drafter", name="m.toml")
        data, _, code = make([old, model], made_at=fx.T2)
        self.assertEqual((code, data["read"][0]["effect"], data["changes"]), (0, "counts-for-nothing", []))


class Lessons(Case):
    def setUp(self):
        super().setUp()
        data, text, _ = make(self.paths, period=fx.PERIOD)
        self.first = data
        self.old = fx.write(self.dir / "docs", "GOALS_20261212T090000Z.md", text)

    def test_a_lesson_suggesting_a_change_is_a_proposed_row_awaiting_a_decision_and_the_goal_is_untouched(self):
        learn = fx.learn_document(self.dir, "GOAL-LOE-0001-E-01")
        data, _, code = make([self.old, learn], made_at=fx.T2)
        self.assertEqual((code, data["changes"]), (0, []))
        self.assertEqual(by_id(data)["GOAL-LOE-0001-E-01"]["sha256"], by_id(self.first)["GOAL-LOE-0001-E-01"]["sha256"])
        (row,) = data["proposed"]
        self.assertEqual((row["item"], row["change"], row["cause"]["kind"], row["cause"]["id"]),
                         ("GOAL-LOE-0001-E-01", "changed", "lesson", "PRP-0001"))
        self.assertIn(row["id"], {r["id"] for r in data["for_a_person"]})

    def test_a_lesson_is_one_read_row_with_the_effect_proposed_and_one_for_another_module_is_left_alone(self):
        learn = fx.learn_document(self.dir, "GOAL-LOE-0001-E-01")
        data, text, _ = make([self.old, learn], made_at=fx.T2)
        self.assertEqual([r for r in data["read"] if r["kind"] == "lesson"],
                         [{"kind": "lesson", "input": upstream(learn)["sha256"], "id": "PRP-0001", "effect": "proposed"}])

    def test_a_lesson_is_addressed_by_the_key_for_and_a_shown_label_is_read_only_in_a_document_that_has_no_such_key(self):
        learn = fx.learn_document(self.dir, "GOAL-LOE-0001-E-01")
        self.assertEqual({i["id"]: i.get("for") for i in upstream(learn)["items"]}, {"PRP-0001": "goals", "PRP-0002": "plans"})
        self.assertFalse(any("shown" in i for i in upstream(learn)["items"]))
        data, _, _ = make([self.old, learn], made_at=fx.T2)
        self.assertEqual([p["cause"]["id"] for p in data["proposed"]], ["PRP-0001"])
        before = fx.learn_document(self.dir, "GOAL-LOE-0001-E-01", before_revision_4=True)
        self.assertFalse(any("for" in i for i in upstream(before)["items"]))
        data, _, _ = make([self.old, before], made_at=fx.T2)     # an item with no `asks` is read as asking for attention (5.2 H1): noted, nothing proposed
        self.assertEqual((data["proposed"], [r["effect"] for r in data["read"] if r["kind"] == "lesson"]), ([], ["noted"]))

    def test_a_label_that_says_goals_is_not_read_where_the_key_for_says_another_module(self):
        items = [phasedoc.new_item("PRP-0001", "proposal", "Reword GOAL-LOE-0001-E-01 so that it is clear.", carried=True, for_="plans",
                                   shown=[{"label": "For", "text": "goals"}]),
                 phasedoc.new_item("PRP-0002", "proposal", "Another note on GOAL-LOE-0001-E-01.", carried=True, for_="goals",
                                   asks="change")]
        doc = {"library": "learn", "version": "0.1.0", "case": fx.CASE, "made_at": "2026-12-16T09:00:00Z", "headline": "Two.", "built_from": [],
               "revised_from": None, "items": items, "assumptions": [], "gaps": [], "changes": [], "proposed": [], "asked": [], "answers": [],
               "read": [], "unused": [], "suggested_timing": []}
        learn = fx.write(self.dir, "LEARN_20261216T090000Z.md", phasedoc.render(phasedoc.prepare(doc)[0]))
        data, _, _ = make([self.old, learn], made_at=fx.T2)
        self.assertEqual([p["cause"]["id"] for p in data["proposed"]], ["PRP-0002"])

    def test_an_item_that_asks_for_attention_or_does_not_say_is_noted_once_and_proposes_and_changes_nothing(self):
        for asks, assumed in (("attention", False), (None, True)):
            with self.subTest(asks=asks):
                learn = fx.learn_document(self.dir, "GOAL-LOE-0001-E-01", asks=asks)
                data, text, code = make([self.old, learn], made_at=fx.T2)
                said = upstream(learn)
                self.assertEqual((code, data["proposed"], data["changes"]), (0, [], []))
                self.assertEqual([r for r in data["read"] if r["kind"] == "lesson"],
                                 [{"kind": "lesson", "input": said["sha256"], "id": i["id"], "effect": "noted", "from": "learn", "text": i["text"]}
                                  for i in said["items"] if i["for"] == "goals"])
                self.assertEqual([a["stands_for"] for a in data["assumptions"] if a["stands_for"] == phasedoc.NO_ASKS], [phasedoc.NO_ASKS] if assumed else [])
                self.assertIn("### For your attention", text)

    def test_a_lesson_that_names_no_goal_is_a_new_proposed_line_for_a_person_to_take_or_leave(self):
        learn = fx.learn_document(self.dir, "the first goal")
        data, _, _ = make([self.old, learn], made_at=fx.T2)
        (row,) = data["proposed"]
        self.assertEqual((row["item"], row["change"], row["cause"]["kind"], row["cause"]["id"]), (None, "added", "lesson", "PRP-0001"))
        item = by_id(data)[row["id"]]
        self.assertEqual((item["kind"], item["state"]), ("line", "proposed"))
        self.assertIn(("proposal", row["id"]), {(r["kind"], r["id"]) for r in data["for_a_person"]})
        self.assertFalse([g for g in data["gaps"] if g["id"].startswith("GAP-lesson")])
        self.assertEqual(data["changes"], [])

    def test_rejecting_the_proposed_row_removes_it_and_it_is_not_proposed_again_while_the_decision_is_handed_in(self):
        learn = fx.learn_document(self.dir, "GOAL-LOE-0001-E-01")
        row = "P-GOAL-LOE-0001-E-01-PRP-0001"
        dec = fx.decision(self.dir, "GOAL-LOE-0001-E-01", by_id(self.first)["GOAL-LOE-0001-E-01"]["sha256"], proposal=row)
        data, _, _ = make([self.old, learn, dec], made_at=fx.T2)
        self.assertEqual((data["proposed"], data["changes"], by_id(data)["GOAL-LOE-0001-E-01"]["state"]), ([], [], "current"))
        self.assertEqual([r["effect"] for r in data["read"] if r["kind"] == "decision"], ["applied"])

    def test_an_issue_is_read_and_proposes_nothing_and_an_outcome_goes_to_eval(self):
        issue = fx.write(self.dir, "issue.toml", "\n".join(['schema = "phase-issue/1"', 'phase = "goals"', 'kind = "unclear"',
                         'what = "The goal is not clear."', 'by = "person:a.rivera"', 'made_at = "2026-12-14T10:00:00Z"']) + "\n")
        out = fx.write(self.dir, "outcome.toml", "\n".join(['schema = "phase-outcome/1"', 'result = "done"', 'by = "person:a.rivera"',
                       'made_at = "2026-12-14T10:00:00Z"', "", "[item]", 'library = "goals"', 'id = "GOAL-LOE-0001-E-01"',
                       f'sha256 = "{by_id(self.first)["GOAL-LOE-0001-E-01"]["sha256"]}"']) + "\n")
        data, _, code = make([self.old, issue, out], made_at=fx.T2)
        self.assertEqual((code, data["changes"], data["proposed"]), (0, [], []))
        self.assertIn({"name": "outcome.toml", "why": "an outcome goes to EVAL: it edits no goal", "fault": False}, data["unused"])
        self.assertEqual(sum(1 for r in data["read"] if r["kind"] == "lesson"), 1)

    def goal_hash(self, data, gid="GOAL-LOE-0001-E-01"):
        return by_id(data)[gid]["sha256"]

    def test_a_recorded_value_and_a_ledger_row_are_shown_beside_the_goal_that_carries_the_measure(self):
        base, _, _ = make(self.paths, period=fx.PERIOD)
        goal = by_id(base)["GOAL-LOE-0001-E-01"]
        out = fx.outcome(self.dir, goal["id"], goal["sha256"], goal["measure"]["id"], 0)
        led = fx.ledger(self.dir, goal["measure"]["id"], key="2")
        data, text, code = make([*self.paths, out, led], period=fx.PERIOD)
        self.assertEqual(code, 0)
        beside = by_id(data)["GOAL-LOE-0001-E-01"]["beside"]
        self.assertEqual([(r["label"], r["text"]) for r in beside],
                         [("Recorded", "2026-12-15: count at the weekly check = 0"), ("Scored", "partly")])
        self.assertEqual(beside[0]["id"], "out-weekly-check")
        self.assertEqual(beside[1]["id"], f"ROW-goals-{goal['measure']['id']}#2")
        self.assertTrue(all(len(r["input"]) == 64 for r in beside))
        self.assertIn("GOAL-LOE-0001-E-01: Recorded: 2026-12-15: count at the weekly check = 0; Scored: partly", text)
        self.assertNotIn("beside", by_id(data)["GOAL-LOE-0002-E-02"])          # another goal carries another measure
        for item in data["items"]:
            self.assertNotIn("Recorded", json.dumps(item["shown"]) if "shown" in item else "")
            self.assertNotIn("Scored", json.dumps(item["shown"]) if "shown" in item else "")
        names = {r["name"] for r in data["unused"]}
        self.assertFalse({"outcome.toml", "ledger.toml"} & names)

    def test_handing_in_a_recorded_value_or_a_score_changes_no_goals_hash_and_is_never_a_change(self):
        first, old = self.first, self.old
        goal = by_id(first)["GOAL-LOE-0001-E-01"]
        out = fx.outcome(self.dir, goal["id"], goal["sha256"], goal["measure"]["id"], 0)
        led = fx.ledger(self.dir, goal["measure"]["id"])
        data, _, code = make([old, self.up, self.lines, self.auth, out, led], made_at=fx.T2)
        self.assertEqual(code, 0)
        self.assertEqual({i["id"]: (i["sha256"], i["state"]) for i in data["items"]}, {i["id"]: (i["sha256"], i["state"]) for i in first["items"]})
        self.assertEqual(data["changes"], [])
        self.assertEqual(len(by_id(data)["GOAL-LOE-0001-E-01"]["beside"]), 2)
        later, _, _ = make([fx.write(self.dir / "docs", "GOALS_20261218T090000Z.md", phasedoc.render(data))], made_at="2026-12-19T09:00:00Z")
        self.assertEqual(by_id(later)["GOAL-LOE-0001-E-01"]["beside"], by_id(data)["GOAL-LOE-0001-E-01"]["beside"])      # carried
        self.assertEqual(later["changes"], [])

    def test_a_record_for_a_measure_no_goal_carries_edits_nothing_and_is_unused_not_a_fault(self):
        led = fx.ledger(self.dir, "a-measure-nobody-here-carries")
        out = fx.outcome(self.dir, "GOAL-LOE-0001-E-01", "0" * 64, "a-measure-nobody-here-carries", 3)
        data, _, code = make([*self.paths, led, out], period=fx.PERIOD)
        self.assertEqual(code, 0)
        base, _, _ = make(self.paths, period=fx.PERIOD)
        self.assertEqual(data["items"], base["items"])
        rows = {r["name"]: r for r in data["unused"]}
        self.assertFalse(rows["ledger.toml"]["fault"])
        self.assertIn("it edits no goal", rows["ledger.toml"]["why"])
        self.assertFalse(rows["outcome.toml"]["fault"])

    def test_the_beside_row_is_for_the_goal_whose_measure_it_is_and_a_retired_goal_gets_none(self):
        first, old = self.first, self.old
        goal = by_id(first)["GOAL-LOE-0002-E-02"]
        dec = fx.decision(self.dir, goal["id"], goal["sha256"])
        led = fx.ledger(self.dir, goal["measure"]["id"])
        data, _, _ = make([old, self.up, self.lines, self.auth, dec, led], made_at=fx.T2)
        self.assertEqual(by_id(data)["GOAL-LOE-0002-E-02"]["state"], "retired")
        self.assertNotIn("beside", by_id(data)["GOAL-LOE-0002-E-02"])


class Command(Case):
    def test_replay_the_same_inputs_case_and_time_give_the_same_bytes_and_the_order_changes_nothing(self):
        a = make(self.paths, period=fx.PERIOD)[1]
        b = make(self.paths, period=fx.PERIOD)[1]
        c = make(list(reversed(self.paths)), period=fx.PERIOD)[1]
        self.assertEqual((a, a), (b, c))

    def test_out_writes_the_family_name_prints_only_the_name_and_never_writes_over(self):
        out = tmp(self)
        code, said, err = run(["phase", *map(str, self.paths), "--made-at", T, "--period", fx.PERIOD, "--case", "C-9", "--out", str(out)])
        self.assertEqual((code, said.strip()), (0, "GOALS_20261212T090000Z.md"))
        first = (out / "GOALS_20261212T090000Z.md").read_bytes()
        code, said, err = run(["phase", *map(str, self.paths), "--made-at", T, "--out", str(out)])
        self.assertEqual((code, said), (1, ""))
        self.assertEqual((out / "GOALS_20261212T090000Z.md").read_bytes(), first)

    def test_out_needs_made_at_and_a_made_at_must_be_a_real_utc_time_and_a_missing_path_is_exit_2(self):
        out = tmp(self)
        self.assertEqual(run(["phase", str(self.up), "--out", str(out)])[0], 2)
        self.assertEqual(list(out.iterdir()), [])
        for bad in ("yesterday", "2026-12-12", "2026-13-12T09:00:00Z", "2026-12-12T09:00:00"):
            self.assertEqual(run(["phase", str(self.up), "--made-at", bad])[0], 2, bad)
        self.assertEqual(run(["phase", str(self.dir / "nope")])[0], 2)
        self.assertEqual(run(["phase", "--no-such-flag"])[0], 2)
        self.assertEqual(run(["phase", str(self.up), "--out", str(self.dir / "nowhere"), "--made-at", T])[0], 2)

    def test_json_prints_only_the_data_block_as_one_canonical_line_also_with_out(self):
        code, out, _ = run(["phase", *map(str, self.paths), "--made-at", T, "--period", fx.PERIOD, "--json"])
        data = json.loads(out)
        self.assertEqual((code, out.count("\n"), data["schema"]), (0, 1, "phase-document/1"))
        folder = tmp(self)
        code, out2, _ = run(["phase", *map(str, self.paths), "--made-at", T, "--period", fx.PERIOD, "--json", "--out", str(folder)])
        self.assertEqual((code, out2), (0, out))
        self.assertEqual(len(list(folder.iterdir())), 1)

    def test_an_unusable_input_is_exit_3_and_a_gap_is_not(self):
        bad = fx.write(self.dir, "x.json", '{"schema": "not-listed/1"}')
        data, _, code = make([*self.paths, bad], period=fx.PERIOD)
        self.assertEqual(code, 3)
        self.assertTrue(any(r["fault"] for r in data["unused"]))
        self.assertEqual(make([self.up], period=fx.PERIOD)[2], 0)

    def test_a_hand_edited_text_is_used_and_exit_3_and_a_hand_edited_data_block_is_unusable(self):
        _, text, _ = make(self.paths, period=fx.PERIOD)
        edited = fx.write(self.dir / "docs", "GOALS_20261212T090000Z.md", text.replace("# 2 goals", "# Two goals"))
        data, _, code = make([edited], made_at=fx.T2)
        self.assertEqual(code, 3)
        self.assertEqual(len(goals(data)), 2)
        broken = fx.write(self.dir / "docs", "GOALS_20261213T090000Z.md", text.replace('"GOAL-LOE-0001-E-01"', '"GOAL-LOE-0001-E-77"', 1))
        data, _, code = make([broken], made_at=fx.T2)
        self.assertEqual((code, goals(data)), (3, []))

    def test_context_and_catalogue_hand_snapshots_in_and_the_private_folder_is_read_only(self):
        ctx = tmp(self)
        (ctx / "goals" / "catalogues").mkdir(parents=True)
        snap = REPO / "goalslib" / "data" / "catalogues" / "hunt-example.json"
        shutil.copy(snap, ctx / "goals" / "catalogues" / "hunt.json")
        before = sorted(p.name for p in ctx.rglob("*"))
        code, out, err = run(["phase", *map(str, self.paths), "--made-at", T, "--period", fx.PERIOD, "--context", str(ctx), "--json"])
        self.assertEqual(code, 0, err)
        self.assertIn("hunt.json", {b["name"] for b in json.loads(out)["built_from"]})
        self.assertEqual(sorted(p.name for p in ctx.rglob("*")), before)
        code, out, _ = run(["phase", *map(str, self.paths), "--made-at", T, "--catalogue", str(snap), "--json"])
        self.assertIn("hunt-example.json", {b["name"] for b in json.loads(out)["built_from"]})
        self.assertEqual(run(["phase", "--catalogue", str(self.dir / "nope.json")])[0], 2)

    def test_the_export_toward_strat2task_is_retired_and_authorities_stays(self):
        self.assertEqual(run(["export", "--for", "strat2task"])[0], 2)
        self.assertEqual(run(["authorities", "--json"])[0], 0)
        self.assertNotIn("export", cli.COMMANDS)

    def test_the_forms_are_the_spines_and_pass_its_record_check(self):
        for kind, args in (("outcome", ["goals", "GOAL-LOE-0001-E-01"]), ("issue", ["--phase", "goals"])):
            code, out, _ = run([kind, "new", *args])
            self.assertEqual(code, 0)
            path = self.dir / f"{kind}.toml"
            path.write_text(out, encoding="utf-8")
            self.assertEqual(records.read(path)[0]["schema"], f"phase-{kind}/1")
        self.assertEqual(run(["outcome", "new", "goals"])[0], 2)
        self.assertEqual(run(["outcome", "new", "nolib", "X-1"])[0], 2)


class Readable(Case):
    def test_sections_1_to_5_fit_two_screens_for_about_ten_goals(self):
        chain = self.chain(objectives=5, effects_each=2)
        for n in (1, 2, 3, 4, 5):
            fx.write(self.lines, f"LOE-{n:04d}.json", fx.line_record(n, f"Line {n} of effort", [f"O-{n:02d}"], f"The end state {n} holds."))
        data, text, _ = make([chain, self.lines, self.auth], period=fx.PERIOD)
        self.assertEqual(len(goals(data)), 10)
        self.assertLessEqual(phasedoc.screens(text), 2, f"{phasedoc.screen_lines(text)} lines")

    def test_the_real_example_fits_two_screens_and_no_text_names_a_hash_before_section_8(self):
        _, text, _ = make(self.paths, period=fx.PERIOD)
        self.assertLessEqual(phasedoc.screens(text), 2)
        above = text.split("## 8. What it was built from")[0]
        self.assertIsNone(re.search(r"\b[0-9a-f]{40,}\b", above))


class Describe(unittest.TestCase):
    def test_it_says_which_revision_it_vendors_and_everything_17_7_asks(self):
        said = describe.build()
        self.assertEqual((said["part17_revision"], said["part17_patch"]), (6, 1))
        phase_block = said["phase"]
        for key in ("inputs", "item_kinds", "id_shape", "same_thing", "catalogues", "siblings", "reference_content", "case_work", "complete_input"):
            self.assertIn(key, phase_block)
        self.assertEqual(phase_block["item_kinds"], ["goal", "line", "authority"])
        self.assertEqual(set(phase_block["id_shape"]), set(phase_block["same_thing"]), set(phase_block["item_kinds"]))
        for kind, shape in phase_block["id_shape"].items():
            self.assertTrue(re.compile(shape))
        self.assertIn("GOAL-", phase_block["same_thing"]["goal"])

    def test_phase_kinds_says_for_each_kind_that_no_outcome_is_written_against_it_as_the_registry_does(self):
        kinds = describe.build()["phase"]["kinds"]
        self.assertEqual(kinds, [{"kind": "goal", "acts": False}, {"kind": "line", "acts": False}, {"kind": "authority", "acts": False}])
        for row in kinds:
            self.assertIs(REGISTRY.acts("goals", row["kind"]), row["acts"])

    def test_the_kinds_the_registry_lists_are_the_registrys_shapes(self):
        goals_entry = REGISTRY.modules["goals"]
        said = describe.build()["phase"]["id_shape"]
        for kind in ("goal", "line", "authority"):
            self.assertEqual(said[kind], goals_entry["kinds"][kind])
        self.assertEqual(said["goal"], "GOAL-LOE-[0-9]{4,}-[OE]-[0-9]{2,}")


if __name__ == "__main__":
    unittest.main()
