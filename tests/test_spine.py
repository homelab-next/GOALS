"""The vendored spine code is HUB's, byte for byte; the registry is a consistent part of HUB's; contract-17.md is HUB's while both say the same
revision and patch of part 17 (HUB's docs/adopting.md section 10). Skipped cleanly where HUB sits not beside this repository."""
import json
import os
import re
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

from .support import REPO, tmp

# HUB (read only): beside this repository, or the checkout GOALS_HUB names. The tests that hold the spine equal to HUB's run only
# where HUB follows the same revision of part 17 as the vendored files: a HUB that has moved on has changed its code.
HUB = Path(os.environ.get("GOALS_HUB") or REPO.parent / "HUB")
FILES = ("phasedoc.py", "records.py", "inputs.py", "canon.py", "text.py", "danger.py", "registry.py")
SPINE = REPO / "goalslib" / "spine"
REVISION = 6          # the revision of part 17 the vendored files follow (goalslib.spine.phasedoc.REVISION says the same)


def hub_revision():
    """The revision of part 17 HUB's code follows, read from its phasedoc.py (None where HUB is not there)."""
    try:
        found = re.search(r"^REVISION = (\d+)", (HUB / "hublib" / "phasedoc.py").read_text(encoding="utf-8"), re.M)
    except OSError:
        return None
    return int(found.group(1)) if found else None


def registry_problems(copy, hub):
    """What is wrong with a library's registry copy against HUB's: every table or entry the copy holds must equal HUB's of the same
    name (a module entry is named by its token). HUB may hold more; an entry HUB lacks, or holds differently, is a problem."""
    problems = []
    for key, value in copy.items():
        if isinstance(value, list) and all(isinstance(item, dict) and "token" in item for item in value):
            held = {item.get("token"): item for item in hub.get(key, []) if isinstance(item, dict)}
            for item in value:
                if item["token"] not in held:
                    problems.append(f"{key} {item['token']}: HUB does not hold it")
                else:
                    for field, said in item.items():
                        there = held[item["token"]].get(field)
                        # a list or a table HUB's entry has grown (a new schema, alias or kind) still holds every item of the copy's
                        ok = (all(x in there for x in said) if isinstance(said, list) and isinstance(there, list)
                              else all(there.get(k) == v for k, v in said.items()) if isinstance(said, dict) and isinstance(there, dict)
                              else there == said)
                        if not ok:
                            problems.append(f"{key} {item['token']}: {field} differs from HUB's")
        elif key not in hub:
            problems.append(f"{key}: HUB does not hold it")
        elif hub[key] != value:
            problems.append(f"{key}: differs from HUB's")
    return problems


def part17_said(cwd, module):
    """(part17_revision, part17_patch) said by `describe --json` of `module`, run in `cwd` (no bytecode is written there)."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    out = subprocess.run([sys.executable, "-m", module, "describe", "--json"], cwd=cwd, env=env, capture_output=True, text=True, check=True)
    said = json.loads(out.stdout)
    return said.get("part17_revision"), said.get("part17_patch")


@unittest.skipUnless(hub_revision() is not None, "HUB is not beside this repository")
class SpineEqualsHub(unittest.TestCase):
    """Run whenever HUB is beside: a HUB at another revision of part 17 is a failure here, never a silent skip (the vendored files are then stale)."""

    def test_hub_follows_the_revision_the_vendored_files_follow(self):
        self.assertEqual(hub_revision(), REVISION)

    def test_each_file_is_hubs(self):
        for name in FILES:
            with self.subTest(name):
                self.assertEqual((SPINE / name).read_bytes(), (HUB / "hublib" / name).read_bytes())

    def test_the_registry_is_a_consistent_part_of_hubs(self):
        copy = tomllib.loads((SPINE / "data" / "registry.toml").read_text(encoding="utf-8"))
        hub = tomllib.loads((HUB / "hublib" / "data" / "registry.toml").read_text(encoding="utf-8"))
        self.assertEqual(registry_problems(copy, hub), [])

    def test_a_registry_entry_hub_lacks_or_holds_differently_fails(self):
        text = (SPINE / "data" / "registry.toml").read_text(encoding="utf-8")
        hub = tomllib.loads(text)
        folder = tmp(self)
        extra = folder / "extra.toml"
        extra.write_text(text + '\n[[module]]\ntoken = "zz-not-in-hub"\nname = "ZZ"\n', encoding="utf-8")
        self.assertEqual(len(registry_problems(tomllib.loads(extra.read_text(encoding="utf-8")), hub)), 1)
        changed = folder / "changed.toml"
        changed.write_text(text.replace('title = "', 'title = "Changed: ', 1), encoding="utf-8")
        self.assertEqual(len(registry_problems(tomllib.loads(changed.read_text(encoding="utf-8")), hub)), 1)
        grown = {"module": [dict(m, schemas=m["schemas"] + ["zz-new/1"]) if m["schemas"] else m for m in hub["module"]]}
        self.assertEqual(registry_problems(hub, grown), [])
        self.assertEqual(len(registry_problems(grown, hub)), sum(1 for m in hub["module"] if m["schemas"]))

    def test_contract_17_is_hubs_while_both_say_the_same_revision_and_patch(self):
        mine, theirs = part17_said(REPO, "goalslib"), part17_said(HUB, "hublib")
        if mine != theirs:
            self.skipTest(f"contract-17.md not compared: this library says part 17 {mine}, HUB says {theirs}")
        self.assertEqual((REPO / "docs" / "contract-17.md").read_bytes(), (HUB / "docs" / "contract-17.md").read_bytes())


class SpineStandsAlone(unittest.TestCase):
    def test_the_vendored_revision_is_the_one_this_test_names_and_the_contract_text_says_it(self):
        from goalslib.spine import phasedoc
        self.assertEqual(phasedoc.REVISION, REVISION)
        self.assertEqual(phasedoc.PATCH, 2)       # revision 6.2: the rulings Q1, Q2
        self.assertIn(f"**Part 17, revision {REVISION}, patch 2.**", (REPO / "docs" / "contract-17.md").read_text(encoding="utf-8"))

    def test_it_imports_the_standard_library_and_itself_only(self):
        import re
        for name in FILES:
            text = (SPINE / name).read_text(encoding="utf-8")
            for line in re.findall(r"^\s*(?:from|import) +([\w.]+)", text, re.M):
                self.assertTrue(line.startswith(".") or line.split(".")[0] in
                                {"json", "math", "os", "re", "tomllib", "hashlib", "datetime", "unicodedata", "pathlib", "getpass",
                                 "socket"}, f"{name}: {line}")

    def test_the_registry_the_spine_reads_is_hubs_as_packaged_and_nothing_is_patched(self):
        from goalslib import spine
        from goalslib.spine import registry
        self.assertIsNot(registry._default, spine.REGISTRY)
        self.assertEqual(spine.REGISTRY.modules, registry.load().modules)
        goals, eval_ = spine.REGISTRY.modules["goals"], spine.REGISTRY.modules["eval"]
        self.assertTrue({"line", "authority"} <= set(goals["kinds"]))
        self.assertIn("goals-line/1", goals["schemas"])
        self.assertIn("eval-ledger/1", eval_["schemas"])

    def test_the_spine_does_not_assign_a_global_default(self):
        text = (SPINE / "__init__.py").read_text(encoding="utf-8")
        self.assertNotIn("_default", text)
        self.assertNotIn("EXTRA", text)
