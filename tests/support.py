"""Helpers of the tests: temporary folders that are removed by their exact path, and a fresh process of the command."""

import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
EXAMPLES = REPO / "goalslib" / "data" / "examples"
INPUTS = REPO / "goalslib" / "data" / "inputs"
CATALOGUES = REPO / "goalslib" / "data" / "catalogues"
KINDS = ("documents", "objectives", "lines", "authorities", "decisions")
_made = []


def place():
    """Where the test folders go: the folder TMPDIR names, else /dev/shm, else the default place."""
    return os.environ.get("TMPDIR") or ("/dev/shm" if os.path.isdir("/dev/shm") else None)


def tmp(test=None):
    """A new folder; removed by its exact path when `test` ends (else at the end of the process)."""
    path = Path(tempfile.mkdtemp(dir=place()))
    _made.append(path)
    if test is not None:
        test.addCleanup(release, path)
    return path


def release(path):
    shutil.rmtree(path, ignore_errors=True)
    if path in _made:
        _made.remove(path)


atexit.register(lambda: [release(path) for path in list(_made)])


def write(folder, name, value):
    """A file `name` (a path under folder) holding the bytes or text given, or value as JSON."""
    path = Path(folder) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(value, bytes):
        path.write_bytes(value)
    elif isinstance(value, str):
        path.write_text(value, encoding="utf-8")
    else:
        path.write_text(json.dumps(value, indent=1, sort_keys=True), encoding="utf-8")
    return path


def _option(argv, name):
    argv = [str(a) for a in argv]
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None


def judged(argv, document):
    """The checker's verdict on an answer: every `--json` answer a test gets goes through lint.check_answer (and an export
    through lint.check_export), against the folder it was made from, so the library and the checker cannot drift apart. Only
    the commands that serve records are judged; the folder is the one --data names, else the shipped examples."""
    from goalslib import lint
    argv = [str(a) for a in argv]
    command = argv[0] if argv else ""
    if command not in ("get", "list", "gaps", "export", "authorities", "add", "approve", "reject"):
        return []
    folder = _option(argv, "--data") or str(EXAMPLES)
    as_of = _option(argv, "--as-of")
    try:
        cats = [a for i, a in enumerate(argv) if i and argv[i - 1] == "--catalogue"]
        problems = lint.check_answer(document, folder, as_of, cats)
        if command in ("export", "authorities") and document.get("ok"):
            problems += lint.check_export(document, folder, as_of)
    except (lint.FolderUnreadable, ValueError):
        return []
    return problems


def inproc(argv, judge=True):
    """(exit code, the parsed answer, standard error) of a command run in this process (much faster than a fresh one). The
    command is given --json; the answer is judged by the checker (`judge=False` for a folder a test has damaged on purpose)."""
    import io
    from unittest import mock
    from goalslib import cli
    out, err = io.TextIOWrapper(io.BytesIO(), encoding="utf-8"), io.StringIO()
    with mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
        code = cli.main([*map(str, argv), "--json"])
    out.flush()
    raw = out.buffer.getvalue().decode("utf-8")
    document = json.loads(raw)
    if judge and document.get("ok") is not None and "--document" not in [str(a) for a in argv]:
        found = judged(argv, document)
        assert not found, f"the checker judges the answer to {' '.join(map(str, argv[:2]))}: {found[:3]}"
    return code, document, err.getvalue()


def examples_copy(test):
    """A copy of the shipped examples in a temporary folder that is removed when the test ends."""
    root = tmp(test)
    for kind in KINDS:
        if (EXAMPLES / kind).is_dir():
            shutil.copytree(EXAMPLES / kind, root / kind)
    return root


def run(argv, env=None, cwd=None):
    """(exit code, stdout, stderr) of a fresh process of the command."""
    base = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(REPO)}
    done = subprocess.run([sys.executable, "-B", "-m", "goalslib", *map(str, argv)], capture_output=True,
                          env={**base, **(env or {})}, cwd=cwd or REPO, timeout=300)
    return done.returncode, done.stdout.decode("utf-8"), done.stderr.decode("utf-8")


def run_json(argv, judge=True, **kw):
    """(exit code, the parsed answer, standard error) of a fresh process of the command, given --json."""
    code, out, err = run([*argv, "--json"], **kw)
    document = json.loads(out)
    if document.get("ok") is not None and judge and "--document" not in [str(a) for a in argv]:
        found = judged([str(a) for a in argv], document)
        assert not found, f"the checker judges the answer to {' '.join(map(str, argv[:2]))}: {found[:3]}"
    return code, document, err
