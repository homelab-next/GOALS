"""Scenarios (design 13.4): invented end-to-end runs of the commands, each in a temporary data folder.

Each folder under data/scenarios/ holds `scenario.toml` and the input files its steps name (`@name` is relative to the
scenario's folder). A step is `run = [...]` (a command, given --json and --data a temporary folder) with the `exit` it must
give and `says` (texts the answer must hold), or `edit = {file, old, new}` (a change by hand to a stored file, the only way a
record is ever changed). At the end the states `list` shows must equal `[expect.states]`, the standings `[expect.standing]`, and
the wordings `[expect] gaps` must all be in what `gaps` says (against `as_of`, when the scenario names one). Nothing here reads
a clock or the network; the temporary folder is removed by its exact path.
"""

import contextlib
import io
import json
import os
import shutil
import tempfile
import tomllib

from . import breaks, contract, lint

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "scenarios")


def names():
    return sorted(n for n in os.listdir(ROOT) if os.path.isfile(os.path.join(ROOT, n, "scenario.toml")))


def command(argv):
    """(exit code, the parsed answer or None) of one command of the library, run in this process."""
    from . import cli
    out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = cli.main(list(argv))
    out.flush()
    try:
        return code, json.loads(out.buffer.getvalue().decode("utf-8"))
    except ValueError:
        return code, None


def _argv(step, base, data):
    out = [os.path.join(base, a[1:]) if a.startswith("@") else a for a in step["run"]]
    return [*out, "--json", "--data", data]


def run_one(name):
    """The result of one scenario: {name, title, steps, problems, ok}."""
    base = os.path.join(ROOT, name)
    with open(os.path.join(base, "scenario.toml"), "rb") as handle:
        spec = tomllib.load(handle)
    problems, made = [], 0
    work = tempfile.mkdtemp(prefix="goals-scenario-")
    try:
        data = os.path.join(work, "data")
        os.mkdir(data)
        for number, step in enumerate(spec["step"], 1):
            label = f"step {number}"
            if "edit" in step:
                edit = step["edit"]
                path = os.path.join(data, edit["file"])
                with open(path, encoding="utf-8") as handle:
                    said = handle.read()
                if edit["old"] not in said:
                    problems.append(f"{label}: the text to change is not in {edit['file']}")
                    continue
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write(said.replace(edit["old"], edit["new"], 1))
                continue
            code, document = command(_argv(step, base, data))
            label += f" ({step['run'][0]})"
            if code != step["exit"]:
                problems.append(f"{label} exited {code}, expected {step['exit']}")
            if document is None:
                problems.append(f"{label} printed no answer")
                continue
            whole = json.dumps(document, sort_keys=True)
            for said in step.get("says", []):
                if said not in whole and json.dumps(said)[1:-1] not in whole:
                    problems.append(f"{label}: the answer does not say: {said}")
        expect = spec.get("expect", {})
        more, made = _checked(data, spec, work)
        problems += more
        code, listed = command(["list", "--json", "--data", data])
        rows = {row["id"]: row for row in (listed or {}).get("data", {}).get("items", [])}
        for ident, want in sorted(expect.get("states", {}).items()):
            have = rows.get(ident, {}).get("state")
            if have != want:
                problems.append(f"{ident} is {have}, expected {want}")
        for ident, want in sorted(expect.get("standing", {}).items()):
            have = rows.get(ident, {}).get("standing")
            if have != want:
                problems.append(f"{ident} has standing {have}, expected {want}")
        if expect.get("gaps"):
            argv = ["gaps", "--json", "--data", data] + (["--as-of", expect["as_of"]] if "as_of" in expect else [])
            code, said = command(argv)
            held = {g for row in (said or {}).get("data", {}).get("items", []) for g in row["gaps"]}
            for want in expect["gaps"]:
                if want not in held:
                    problems.append(f"gaps does not say: {want}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return {"name": name, "title": spec.get("title", ""), "steps": len(spec["step"]), "problems": problems,
            "breaks": made, "ok": not problems}


def _checked(data, spec, work):
    """The folder the steps left, judged by the independent checker: no hard problem; the states and flags `list` shows equal
    the derived ones, the gaps `gaps` lists equal the derived ones; then every deliberate break of a copy is refused."""
    out = []
    found, _ = lint.check_folder(data)
    damaged = spec.get("expect", {}).get("hard", [])      # codes of the problems a hand edit in the steps is MEANT to cause
    out += [f"the checker reports a problem in the stored folder: {p}" for p in found
            if p.split(" ", 1)[0] not in damaged]
    out += [f"the checker does not refuse the hand edit: expected {code}" for code in damaged
            if not any(p.split(" ", 1)[0] == code for p in found)]
    as_of = spec.get("expect", {}).get("as_of")
    for argv in (["list"], ["gaps"], ["export", "--for", "strat2task"], ["authorities"]):
        argv = argv + (["--as-of", as_of] if as_of else [])
        code, document = command([*argv, "--json", "--data", data])
        if document is not None and document.get("ok") is not None:
            out += [f"the checker judges {argv[0]}: {p}" for p in lint.check_answer(document, data, as_of)]
            if argv[0] in ("export", "authorities") and document.get("ok"):
                out += [f"the checker judges the {argv[0]} document: {p}" for p in lint.check_export(document, data, as_of)]
    made = 0
    for name in breaks.names() if not found else ():       # a folder already refused would refuse every break
        copy = os.path.join(work, "break")
        shutil.copytree(data, copy)
        try:
            codes = breaks.apply(copy, name)
            if codes is None:
                continue
            made += 1
            refused, problems = breaks.refused(copy, codes)
            if not refused:
                out.append(f"the break `{name}` is not refused by the checker (expected {'/'.join(codes)}; it said: "
                           f"{'; '.join(problems[:2]) or 'nothing'})")
        finally:
            shutil.rmtree(copy, ignore_errors=True)
    least = 0 if found else spec.get("breaks", 8)
    if made < least:
        out.append(f"only {made} deliberate breaks apply to this folder, at least {least} are wanted")
    return out, made


def run_all(only=None):
    return [run_one(n) for n in names() if only is None or n == only]


def answer(results, private=False):
    """(the answer, the exit code) of `goals scenarios`."""
    failed = [r for r in results if not r["ok"]]
    if failed:
        problems = [f"{r['name']}: {p}" for r in failed for p in r["problems"]][:200]
        document = contract.failure("scenarios", "rejected", f"{len(failed)} of {len(results)} scenarios failed",
                                    problems=problems, private=private)
        return document, contract.exit_of(document)
    rows = [{"name": r["name"], "title": r["title"], "steps": r["steps"], "breaks": r["breaks"]} for r in results]
    data = {"scenarios": rows, "total": len(rows), "failed": 0, "more": 0,
            "text": "\n".join(f"{r['name']}  steps {r['steps']}  breaks refused {r['breaks']}" for r in results)}
    document = contract.answer("scenarios", data, private=private)
    return document, contract.exit_of(document)
