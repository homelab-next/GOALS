"""The `phase` verb of the command line (contract 17.2): the arguments, the exit codes and what is printed; and the two forms."""

import os
import sys

from . import context, phase
from .phase import library_of
from .spine import REGISTRY, inputs, phasedoc, records
from .spine.canon import canonical
from .spine.text import is_time  # noqa: F401  (the MCP server reads it from here)

MAX_OBJECTS = 100


def say(message):
    print(f"goals: {message}", file=sys.stderr)


def read_all(paths):
    """The inputs, each read on its own so that no one input can stop the others: an input that cannot be read is an unused row
    with a fault, never an exception."""
    found = []
    for path in paths:
        try:
            found.append(inputs.read_input(path, REGISTRY))
        except Exception:
            found.append(inputs._unused(os.path.basename(os.fspath(path)) or "input", "cannot be read"))
    return inputs.Loaded(found, REGISTRY)


def document(paths, case, made_at, period=None):
    """(the sealed data, the Markdown text) for some inputs."""
    loaded = read_all(paths)
    data, cuts = phasedoc.prepare(phase.build(loaded, case, made_at, period))
    return data, phasedoc.render(data)


def run(args, environ=None):
    """The exit code of `goals phase`."""
    environ = os.environ if environ is None else environ
    if args.made_at is not None and not is_time(args.made_at):
        say("--made-at must be a real UTC time, YYYY-MM-DDTHH:MM:SSZ")
        return 2
    if args.out is not None and args.made_at is None:
        say("--out needs --made-at: the file is named for the time it was made")
        return 2
    gone = inputs.missing([*args.inputs, *args.catalogue])
    if gone:
        say("an input does not exist")
        return 2
    overlay = context.load(context.resolve(args.context, environ))
    paths = [*args.inputs, *args.catalogue, *(path for _, path in overlay.paths)]
    for note in overlay.notes:
        say(f"note: {note}")
    data, text = document(paths, args.case, args.made_at, args.period)
    code = phasedoc.exit_code(data)
    if args.out is not None:
        try:
            name = phasedoc.write(args.out, phase.TOKEN, args.made_at, text)
        except FileExistsError:
            say("the file exists and is never written over")
            return 1
        except (FileNotFoundError, NotADirectoryError):
            say("the folder to write into does not exist")
            return 2
        if not args.json:
            print(name)
    if args.json:
        sys.stdout.write(canonical(data).decode("utf-8") + "\n")
    elif args.out is None:
        sys.stdout.write(text)
    return code


def form(kind, args):
    """`goals outcome new DOCUMENT ITEM` and `goals issue new [DOCUMENT [ITEM]]`: the blank form of the record, in TOML, with what is known filled in:
    the item, its hash, the document's hash and the ready `id` (17.9, E9), and a first comment line where no outcome is written against the kind of
    item. The older spelling `outcome new LIBRARY ITEM [--sha256 HASH]` stays. The form is the spine's (HUB's `records.form`); nothing is written."""
    if args.library is not None and os.path.isfile(args.library):
        found = inputs.read_input(args.library, REGISTRY)
        if found.kind != "document":
            say("the file is not a phase document")
            return 2
        library = library_of(found.value.get("library"))
        item = None
        if args.item is not None:
            item = next((i for i in found.value.get("items", []) if isinstance(i, dict) and i.get("id") == args.item), None)
            if item is None:
                say("the document holds no item of that ID")
                return 2
        fill = {"library": library or "", "id": item["id"], "sha256": item.get("sha256", "")} if item else {}
        if item and REGISTRY.acts(library, item.get("kind")) is False:
            fill["acts"] = False                                 # E2, E9: no outcome is written against this kind of item
        fill.update(document=found.sha256, phase=library or "")
    else:
        if (args.library is None) != (args.item is None):
            say("name both the library and the item, or neither")
            return 2
        if args.library is not None and phase.library_of(args.library) is None:
            say("the library is not a module of the registry")
            return 2
        library = phase.library_of(args.library) if args.library else ""
        fill = {"library": library, "id": args.item or "", "sha256": args.sha256, "document": args.document, "phase": args.phase}
    try:
        text = records.form(kind, **fill)
    except (ValueError, TypeError):
        say("the form cannot be made")
        return 1
    sys.stdout.write(text)
    return 0


def from_objects(objects, case=None, made_at=None, period=None):
    """(the sealed data, the text) for documents handed in as objects (the MCP tool): each object is written to a folder of its
    own, as a file, and read exactly as a file would be, so that nothing is read differently. A phase document is an object of
    the data of a document; a record is an object with a `schema`. The folder is removed by its exact path."""
    import json
    import shutil
    import tempfile
    from pathlib import Path
    folder = Path(tempfile.mkdtemp(prefix="goals-phase-"))
    try:
        paths = []
        for number, value in enumerate(objects[:MAX_OBJECTS], 1):
            if isinstance(value, dict) and value.get("schema") == phasedoc.SCHEMA:
                path = folder / f"document-{number:03d}.md"
                try:
                    path.write_text(phasedoc.render(value), encoding="utf-8")
                except (ValueError, TypeError, KeyError, AttributeError):
                    path = folder / f"document-{number:03d}.json"      # not a document: read, and set aside as unusable
                    path.write_text(json.dumps(value, default=str), encoding="utf-8")
            else:
                path = folder / f"record-{number:03d}.json"
                try:
                    path.write_text(json.dumps(value, allow_nan=False), encoding="utf-8")
                except (ValueError, TypeError, RecursionError):
                    path.write_text("null", encoding="utf-8")
            paths.append(path)
        return document(paths, case, made_at, period)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
