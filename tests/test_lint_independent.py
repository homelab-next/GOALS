"""The checker shares nothing with the library: it imports the standard library only, and no goalslib module. Also the
guard on the tests: a temporary folder is made through the one helper of lintdata and no other way."""
import ast
import pathlib
import subprocess
import sys
import unittest

REPO = pathlib.Path(__file__).resolve().parents[1]
LINT = REPO / "goalslib" / "lint.py"
TESTS = REPO / "tests"
PLACES = ("/" + "tmp", "/" + "dev/shm", "/" + "var/tmp")
NETWORK_OR_PROCESS = {"socket", "ssl", "http", "urllib", "ftplib", "smtplib", "subprocess", "multiprocessing", "asyncio",
                      "selectors", "xmlrpc", "requests"}


def imported_roots(tree):
    roots = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots += [(a.name.split(".")[0], 0) for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            roots.append(((node.module or "").split(".")[0], node.level))
    return roots


class Independent(unittest.TestCase):
    def setUp(self):
        self.tree = ast.parse(LINT.read_text(encoding="utf-8"))

    def test_only_the_standard_library_is_imported(self):
        for name, level in imported_roots(self.tree):
            with self.subTest(name):
                self.assertEqual(level, 0, "a relative import")
                self.assertIn(name, sys.stdlib_module_names)
                self.assertNotEqual(name, "goalslib")

    def test_no_network_or_process_library_is_imported(self):
        for name, _ in imported_roots(self.tree):
            self.assertNotIn(name, NETWORK_OR_PROCESS)

    def test_no_import_is_hidden_in_a_call(self):
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call):
                fn = node.func
                name = fn.id if isinstance(fn, ast.Name) else getattr(fn, "attr", "")
                self.assertNotIn(name, ("__import__", "import_module", "exec", "eval", "system", "popen"))

    def test_it_names_no_other_module_of_the_package(self):
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                self.assertNotRegex(node.value, r"\bgoalslib\.(?!lint\b)\w+")

    def test_it_runs_without_the_package_importing_any_other_module(self):
        code = ("import sys; import goalslib.lint; "
                "print(sorted(m for m in sys.modules if m.startswith('goalslib.') and m != 'goalslib.lint'))")
        done = subprocess.run([sys.executable, "-B", "-c", code], cwd=str(REPO), capture_output=True, timeout=60,
                              env={"PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(REPO)})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.decode().strip(), "[]", "importing the checker pulled in the library")

    def test_the_test_data_calls_no_goalslib_module(self):
        tree = ast.parse((TESTS / "lintdata.py").read_text(encoding="utf-8"))
        for name, _ in imported_roots(tree):
            self.assertNotEqual(name, "goalslib")


class TempGuard(unittest.TestCase):
    """Every temporary folder of these tests comes from lintdata.tmp, which registers its own cleanup."""

    FILES = ("test_lint.py", "test_lint_independent.py", "test_lint_leaf_mutation.py")

    def test_no_test_makes_or_removes_a_folder_by_another_way(self):
        for name in self.FILES:
            tree = ast.parse((TESTS / name).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute) and node.attr in ("mkdtemp", "TemporaryDirectory", "mkstemp", "gettempdir",
                                                                     "NamedTemporaryFile", "rmtree", "unlink", "rmdir"):
                    self.fail(f"{name} line {node.lineno} uses {node.attr}")
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.startswith(PLACES):
                    self.fail(f"{name} line {node.lineno} names a temporary place")

    def test_the_one_helper_registers_cleanup(self):
        tree = ast.parse((TESTS / "lintdata.py").read_text(encoding="utf-8"))
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "tmp")
        calls = [n.func.attr for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)]
        self.assertIn("addCleanup", calls)
        self.assertIn("mkdtemp", calls)


if __name__ == "__main__":
    unittest.main()
