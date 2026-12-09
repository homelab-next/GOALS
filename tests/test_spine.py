"""The vendored spine is HUB's code, byte for byte, where HUB sits beside this repository (skipped cleanly where it does not)."""
import re
import unittest

import os
from pathlib import Path

from .support import REPO

# HUB (read only): beside this repository, or the checkout GOALS_HUB names. The tests that hold the spine equal to HUB's run only
# where HUB follows the same revision of part 17 as the vendored files: a HUB that has moved on has changed its code.
HUB = Path(os.environ.get("GOALS_HUB") or REPO.parent / "HUB")
FILES = ("phasedoc.py", "records.py", "inputs.py", "canon.py", "text.py", "danger.py", "registry.py", "data/registry.toml")
SPINE = REPO / "goalslib" / "spine"
REVISION = 5          # the revision of part 17 the vendored files follow (goalslib.spine.phasedoc.REVISION says the same)


def hub_revision():
    """The revision of part 17 HUB's code follows, read from its phasedoc.py (None where HUB is not there)."""
    try:
        found = re.search(r"^REVISION = (\d+)", (HUB / "hublib" / "phasedoc.py").read_text(encoding="utf-8"), re.M)
    except OSError:
        return None
    return int(found.group(1)) if found else None


@unittest.skipUnless(hub_revision() == REVISION, "HUB is not beside this repository, or follows another revision of part 17")
class SpineEqualsHub(unittest.TestCase):
    def test_each_file_is_hubs(self):
        for name in FILES:
            with self.subTest(name):
                self.assertEqual((SPINE / name).read_bytes(), (HUB / "hublib" / name).read_bytes())

    def test_the_contract_is_hubs(self):
        self.assertEqual((REPO / "docs" / "contract-17.md").read_bytes(), (HUB / "docs" / "contract-17.md").read_bytes())


class SpineStandsAlone(unittest.TestCase):
    def test_the_vendored_revision_is_the_one_this_test_names_and_the_contract_text_says_it(self):
        from goalslib.spine import phasedoc
        self.assertEqual(phasedoc.REVISION, REVISION)
        self.assertEqual(phasedoc.PATCH, 2)       # revision 5.2: an item for a module asks for a change or for attention
        self.assertIn(f"**Part 17, revision {REVISION}.**", (REPO / "docs" / "contract-17.md").read_text(encoding="utf-8"))

    def test_it_imports_the_standard_library_and_itself_only(self):
        import re
        for name in FILES[:-1]:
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
