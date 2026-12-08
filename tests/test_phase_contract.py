"""`goals phase` against the family contract: HUB's conformance kit and independent checker where HUB sits beside this repository
(skipped cleanly where it does not), and the same rules stated again here, which need no HUB."""
import json
import os
import shutil
import sys
import unittest

from goalslib import mcp, phase, phasecmd
from goalslib.spine import REGISTRY, phasedoc
from . import phase_fixtures as fx
from .support import REPO, run, tmp
from .test_phase import by_id, goals, make, shown

HUB = fx.HUB
HAVE_HUB = fx.HUB_SAME_REVISION
# the rules of revision 2 of the kit; a later revision may add rules that a library built to revision 2 does not meet
RULES_R2 = ("same-bytes", "text-from-data", "input-order", "missing-input-is-a-gap", "bad-path-is-exit-2", "out-needs-made-at",
            "never-overwrites", "exit-codes", "document-passes-check", "second-call-changes-nothing", "changes-are-exact",
            "every-change-has-a-cause", "outcome-never-edits-an-item", "describe-says-17-7", "legend-after-the-work",
            "no-wording-workaround", "a-view-is-not-a-case-document", "checkers-agree", "no-path-machine-or-account")


def registry_with_goal():
    """HUB's registry as vendored, with the kind `goal` added to GOALS's entry: HUB's registry does not list it yet. Only used to
    show that, with the kind listed, the independent checker finds nothing to note."""
    from goalslib.spine.registry import Registry
    mine = dict(REGISTRY.modules["goals"])
    mine["kinds"] = {**mine["kinds"], "goal": phase_shape()}
    return Registry([mine if m["token"] == "goals" else m for m in REGISTRY.modules.values()])


def phase_shape():
    from goalslib import describe
    return describe.PHASE["id_shape"]["goal"]


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = tmp(self)
        self.lines, self.auth = fx.lines(self.dir), fx.authorities(self.dir)
        self.paths = [fx.UP1, self.lines, self.auth]


class Checks(Case):
    """Every document passes the builder's own check, alone and with its inputs; with HUB beside, the independent checker too."""

    def judge(self, doc, inputs=None, reg=None):
        from hublib import lint
        table = (reg or REGISTRY).table()
        if inputs is None:
            return lint.check_file(str(doc), table)
        return lint.check_with_inputs(str(doc), [str(p) for p in inputs], table)

    def write(self, paths, made_at=fx.T1, extra=()):
        folder = tmp(self)
        code, out, err = run(["phase", *map(str, paths), "--case", fx.CASE, "--made-at", made_at, "--out", str(folder), *extra])
        self.assertIn(code, (0, 3), err)
        return folder / out.strip()

    def documents(self):
        first = self.write(self.paths, extra=["--period", fx.PERIOD])
        second_inputs = [first, fx.UP2]
        second = self.write(second_inputs, fx.T2)
        text = fx.owner_text(self.dir)
        degraded_inputs = [fx.UP1, *text]
        degraded = self.write(degraded_inputs, fx.TD)
        subsets = [[fx.UP1], [], [self.lines, self.auth], [fx.UP1, self.lines]]
        return [(first, self.paths), (second, second_inputs), (degraded, degraded_inputs)] + [(self.write(s), s) for s in subsets]

    def test_every_document_passes_the_builders_own_check_alone_and_with_its_inputs(self):
        for doc, given in self.documents():
            with self.subTest(doc=doc.name, inputs=len(given)):
                self.assertEqual(phasedoc.check(doc, registry=REGISTRY)[0], [])
                self.assertEqual(phasedoc.check(doc, given, registry=REGISTRY)[0], [])

    @unittest.skipUnless(HAVE_HUB, "HUB is not beside this repository, or follows another revision of part 17")
    def test_every_document_passes_the_independent_checker_alone_and_with_its_inputs(self):
        sys.path.insert(0, str(HUB))
        self.addCleanup(sys.path.remove, str(HUB))
        reg = registry_with_goal()
        for doc, given in self.documents():
            with self.subTest(doc=doc.name, inputs=len(given)):
                self.assertEqual(self.judge(doc, reg=reg), ([], []))
                self.assertEqual(self.judge(doc, given, reg=reg), ([], []))
                problems, notes = self.judge(doc)                   # with HUB's registry as it is: only the kind `goal` is noted
                self.assertEqual(problems, [])
                self.assertTrue(all("'goal' of 'goals' has no ID shape" in n for n in notes), notes)

    @unittest.skipUnless(HAVE_HUB, "HUB is not beside this repository, or follows another revision of part 17")
    def test_a_proposal_whose_words_are_done_applied_and_accepted_is_shown_as_given_and_passes(self):
        sys.path.insert(0, str(HUB))
        self.addCleanup(sys.path.remove, str(HUB))
        said = "The change was done, applied and accepted already."
        fx.write(self.dir / "owner", "lines.txt", said + "\n")
        body = ['schema = "phase-proposal/1"', 'id = "p-1"', 'by = "model:x"', "", "[source]", 'file = "lines.txt"', f'text = "{said}"', "",
                "[becomes]", 'library = "goals"', 'kind = "line"', f'text = "{said}"']
        prop = fx.write(self.dir / "owner", "p1.toml", "\n".join(body) + "\n")
        inputs = [fx.UP1, self.dir / "owner" / "lines.txt", prop]
        doc = self.write(inputs)
        self.assertIn(said, doc.read_text(encoding="utf-8"))
        self.assertEqual(self.judge(doc, inputs, registry_with_goal()), ([], []))

    def test_the_text_is_the_text_the_hash_covers_and_nothing_above_the_data_names_a_path_or_a_machine(self):
        _, text, _ = make(self.paths, period=fx.PERIOD)
        above = text.split("```json phase-document/1")[0]
        self.assertEqual(phasedoc.text_hash(above), json.loads(text.split("```json phase-document/1\n")[1].split("\n```")[0])["text_sha256"])
        for word in ("/" + "home", "/" + "dev/shm", "/" + "tmp"):
            self.assertNotIn(word, text)


@unittest.skipUnless(HAVE_HUB, "HUB is not beside this repository, or follows another revision of part 17")
class Kit(Case):
    def test_the_kit_runs_clean_against_goals_phase(self):
        sys.path.insert(0, str(HUB))
        self.addCleanup(sys.path.remove, str(HUB))
        from hublib import conformance
        changed = tmp(self)
        shutil.copytree(self.lines, changed / "lines")
        shutil.copytree(self.auth, changed / "authorities")
        shutil.copy(fx.UP1, changed / fx.UP1.name)
        rec = json.loads((changed / "lines" / "LOE-0001.json").read_text())
        fx.write(changed / "lines", "LOE-0001.json", {**rec, "name": "Detect and respond fast", "period": "the second quarter of 2027"})
        work = tmp(self)
        results = conformance.run([sys.executable, "-B", "-m", "goalslib"], self.paths, work,
                                  changed=[changed / fx.UP1.name, changed / "lines", changed / "authorities"], registry=registry_with_goal(),
                                  env={"PYTHONPATH": str(REPO)})
        named = {r.name: r for r in results}
        for rule in RULES_R2:
            if rule in named:
                self.assertTrue(named[rule].ok, f"{rule}: {named[rule].detail}")
        self.assertTrue(set(RULES_R2[:-1]) <= set(named))

    def test_hubs_describe_check_accepts_ours(self):
        sys.path.insert(0, str(HUB))
        self.addCleanup(sys.path.remove, str(HUB))
        from hublib import describe as hub_describe
        from goalslib import describe
        self.assertEqual(hub_describe.phase_problems(describe.build()), [])


class Registry(unittest.TestCase):
    """What HUB's registry needs for `goals`: the kind `goal` and its ID shape. The records and the other kinds are listed already."""

    def test_the_registry_lists_goals_line_and_authority_records_and_kinds_and_not_the_kind_goal(self):
        entry = REGISTRY.modules["goals"]
        self.assertTrue({"goals-line/1", "goals-authority/1"} <= set(entry["schemas"]))
        self.assertEqual({k for k in ("line", "authority") if k in entry["kinds"]}, {"line", "authority"})
        self.assertNotIn("goal", entry["kinds"])

    @unittest.skipUnless(HAVE_HUB, "HUB is not beside this repository, or follows another revision of part 17")
    def test_describe_phase_equals_hubs_registry_entry_for_the_kinds_it_lists(self):
        import re
        text = (HUB / "hublib" / "data" / "registry.toml").read_text(encoding="utf-8")
        from goalslib import describe
        said = describe.PHASE["id_shape"]
        block = text.split('token = "goals"')[1].split("[[module]]")[0]
        for kind in ("line", "authority"):
            self.assertIn(f'{kind} = "{said[kind]}"', block)
        if re.search(r'^goal = ', block, re.M):                       # once HUB lists it, the two must be equal
            self.assertIn(f'goal = "{said["goal"]}"', block)


class Mcp(Case):
    def test_goals_phase_answers_with_the_data_of_the_document_for_documents_handed_in_as_objects(self):
        objects = [phasedoc.parse(fx.UP1)[0], *[json.loads(p.read_text()) for p in sorted(self.lines.iterdir())],
                   *[json.loads(p.read_text()) for p in sorted(self.auth.iterdir())]]
        server = mcp.Server()
        line = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "goals_phase", "arguments": {
            "documents": objects, "case": fx.CASE, "made_at": fx.T1, "period": fx.PERIOD}}}).encode()
        reply = server.answer(line)["result"]
        self.assertFalse(reply["isError"])
        data = reply["structuredContent"]
        self.assertEqual([g["id"] for g in goals(data)], ["GOAL-LOE-0001-E-01", "GOAL-LOE-0002-E-02"])
        by_file = phasecmd.document([fx.UP1, self.lines, self.auth], fx.CASE, fx.T1, fx.PERIOD)[0]
        self.assertEqual([i["sha256"] for i in goals(data)], [i["sha256"] for i in goals(by_file)])
        self.assertEqual(reply["content"][0]["text"], phasedoc.render(data))

    def test_goals_phase_is_read_only_refuses_a_bad_time_and_removes_the_folder_it_made(self):
        from unittest import mock
        made, base = [], tmp(self)

        def folder(**kw):
            made.append(str(base / f"made-{len(made)}"))
            os.mkdir(made[-1])
            return made[-1]
        server = mcp.Server()
        ask = lambda args: server.answer(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                                      "params": {"name": "goals_phase", "arguments": args}}).encode())["result"]
        with mock.patch("tempfile.mkdtemp", side_effect=folder):
            self.assertFalse(ask({"documents": [{"schema": "goals-line/1"}], "made_at": fx.T1})["isError"])
            self.assertTrue(ask({"documents": [], "made_at": "yesterday"})["isError"])
            self.assertTrue(ask({"documents": [1, 2]})["isError"])
            self.assertTrue(ask({"documents": [], "extra": 1})["isError"])
        self.assertEqual(len(made), 1)
        self.assertFalse(os.path.exists(made[0]))
        tool = next(t for t in server.answer(b'{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}')["result"]["tools"] if t["name"] == "goals_phase")
        self.assertEqual(tool["annotations"], {"readOnlyHint": True, "openWorldHint": False})


if __name__ == "__main__":
    unittest.main()
