"""The invented end-to-end scenarios: each runs the commands in a temporary data folder and must end in the states it says."""
import unittest
from unittest import mock

from goalslib import scenarios
from .support import run_json


class Scenarios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = scenarios.run_all()

    def test_there_are_six_or_more_and_every_one_passes(self):
        self.assertGreaterEqual(len(self.results), 6)
        for result in self.results:
            with self.subTest(result["name"]):
                self.assertEqual(result["problems"], [])

    def test_the_scenarios_the_design_names_are_all_there(self):
        names = {r["name"] for r in self.results}
        for name in ("clear-to-goals", "hostile-text", "duplicate-intake", "stale-decision", "missing-reason", "unknown-level",
                     "lapsed-authority", "conflicting-authorities", "superseded-record", "review-due", "model-content"):
            self.assertIn(name, names)

    def test_a_wrong_expected_state_fails_the_run(self):
        real = scenarios.command

        def lying(argv):
            code, doc = real(argv)
            if argv[0] == "list" and doc:
                for row in doc["data"]["items"]:
                    row["state"] = "approved-stated"
            return code, doc

        with mock.patch.object(scenarios, "command", side_effect=lying):
            result = scenarios.run_one("missing-reason")
        self.assertFalse(result["ok"])

    def test_a_wrong_exit_fails_the_run(self):
        with mock.patch.object(scenarios, "command", return_value=(0, {"data": {"items": []}, "notes": []})):
            self.assertFalse(scenarios.run_one("missing-reason")["ok"])

    def test_the_command(self):
        code, found, _ = run_json(["scenarios"])
        self.assertEqual((code, found["ok"], found["data"]["failed"]), (0, True, 0))
        self.assertGreaterEqual(found["data"]["total"], 6)


if __name__ == "__main__":
    unittest.main()
