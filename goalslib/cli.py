"""The goals command: describe the library, list what it holds, get one record or one part of it, list the gaps, write the
catalogue, print a template, store records from files (add), state a person's decision on one (approve, reject), print the
authorities (authorities), the phase document (phase) and run the invented scenarios.

With --json a command prints one library-answer/1 (or the catalogue or describe document) and nothing else; a command line
that cannot be read is then answered with the error unknown-argument. Without --json it prints a text form. Only add, approve
and reject write, and only their own records under --data; nothing is run or fetched. The library takes no action.

Exit 0 done; 3 served with something left out or odd; 1 refused or a failed check; 2 input it does not know or cannot read.
"""

import argparse
import os
import sys
import traceback

from . import (catalogue, checkcmd, context, contract, decide, describe, export, intake, phasecmd, serve, snapshot, store, template)
from .canon import dumps
from .model import TOKEN

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "examples")
COMMANDS = ("describe", "catalogue", "get", "list", "gaps", "template", "add", "approve", "reject", "authorities",
            "check", "scenarios", "phase", "outcome", "issue")


class Unreadable(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def __init__(self, **kw):
        super().__init__(allow_abbrev=False, **kw)

    def error(self, message):
        raise Unreadable(message)


def parser():
    top = Parser(prog=TOKEN, description="Guidance, objectives, authorities, lines and strategy: records only; nothing here acts.")
    common = Parser(add_help=False)
    common.add_argument("--json", action="store_true", help="print the library-answer/1 document")
    common.add_argument("--data", help="a data folder of stored records; without it the invented examples are read")
    common.add_argument("--context", help="the private folder; only its goals/ folder is read (else FAMILY_PRIVATE_DIR)")
    snaps = Parser(add_help=False)
    snaps.add_argument("--catalogue", action="append", default=[], metavar="FILE",
                       help="one library's catalogue --json output (library-catalogue/1); repeatable")
    asof = Parser(add_help=False)
    asof.add_argument("--as-of", dest="as_of", metavar="D",
                      help="YYYY-MM-DD: review-due, lapsed and not-yet-valid are checked against it (nothing reads a clock)")
    sub = top.add_subparsers(dest="command", parser_class=Parser, required=True)
    sub.add_parser("describe", parents=[common], help="what the library emits")
    sub.add_parser("catalogue", parents=[common], help="the records as a library-catalogue/1 document")
    one = sub.add_parser("get", parents=[common, snaps, asof], help="one record, or one section of it")
    one.add_argument("id")
    one.add_argument("--section")
    many = sub.add_parser("list", parents=[common, snaps, asof], help="the records")
    many.add_argument("--kind")
    many.add_argument("--state")
    many.add_argument("--level")
    many.add_argument("--query")
    many.add_argument("--limit")
    gap = sub.add_parser("gaps", parents=[common, snaps, asof], help="every gap: what is missing, stale or in conflict")
    gap.add_argument("--limit")
    tpl = sub.add_parser("template", parents=[common], help="a commented skeleton to fill (reads no data folder)")
    tpl.add_argument("kind")
    only = Parser(add_help=False)
    only.add_argument("--json", action="store_true", help="print the library-answer/1 document")
    sub.add_parser("scenarios", parents=[only], help="run the invented end-to-end scenarios")
    add = sub.add_parser("add", parents=[common, snaps], help="store records from TOML files (needs --data to store)")
    add.add_argument("kind")
    add.add_argument("files", nargs="*", metavar="FILE")
    add.add_argument("--date", required=True, help="YYYY-MM-DD: nothing here reads a clock")
    for word in ("approve", "reject"):
        dec = sub.add_parser(word, parents=[common], help=f"write a stated {word} decision on a record (needs --data)")
        dec.add_argument("id")
        dec.add_argument("--by", required=True, help="who decides: a typed name proves nothing, so it is only stated")
        dec.add_argument("--date", required=True, help="YYYY-MM-DD: nothing here reads a clock")
        if word == "reject":
            dec.add_argument("--reason", help="why (required: a reject without one is refused)")
    aut = sub.add_parser("authorities", parents=[common, snaps, asof], help="print goals-authorities/1")
    aut.add_argument("--for", dest="target", metavar="TOKEN")
    aut.add_argument("--document", action="store_true", help="print the goals-authorities/1 document alone, not the answer")
    sub.add_parser("check", parents=[common, snaps, asof],
                   help="the independent checker over the data folder: exit 0 clean, 3 notes, 1 a problem, 2 unreadable")
    ph = sub.add_parser("phase", parents=[snaps], help="from the Strat2Task document, the owner's lines and a period: the goals for the period")
    ph.add_argument("inputs", nargs="*", metavar="INPUT")
    ph.add_argument("--case", help="the case or effort this belongs to")
    ph.add_argument("--made-at", dest="made_at", help="when this was made: a real UTC time YYYY-MM-DDTHH:MM:SSZ")
    ph.add_argument("--out", help="write the document into this folder under its family name and print the name")
    ph.add_argument("--context", help="the private folder; only its goals/ folder is read (else FAMILY_PRIVATE_DIR)")
    ph.add_argument("--period", help="the period the goals are for, in the owner's words (a quarter, a year)")
    ph.add_argument("--json", action="store_true", help="print only the data block of the document, as one canonical line")
    for word in ("outcome", "issue"):
        form = sub.add_parser(word, help=f"print a blank phase-{word}/1 form to fill (the form is the spine's)")
        form.add_argument("verb", choices=["new"])
        form.add_argument("library", nargs="?", metavar="DOCUMENT", help="the phase document the item is in (or, as before, the library of the item)")
        form.add_argument("item", nargs="?", metavar="ITEM", help="the item's ID")
        form.add_argument("--sha256", default="", help="the item's own hash, if known")
        form.add_argument("--document", default="", help="(outcome) the data hash of the document acted on")
        form.add_argument("--phase", default="", help="(issue) the module's token, so the issue can be routed")
    return top


def _limit(value):
    if value is None:
        return None
    return int(value) if value.isascii() and value.isdigit() else value


def text_of(document):
    """An answer as the text form: the status line first, then the notes, then what it says."""
    data = document["data"]
    head = document["trust"]["line"] if document.get("trust") else "status: none"
    out = [head] + [f"note: {note}" for note in document["notes"]]
    if "text" in data:
        out.append(data["text"])
    elif data.get("schema") == "goals-authorities/1":
        for kind in ("authorities", "lapsed", "not_yet_valid", "unapproved", "superseded"):
            out += [f"{kind}  {row['id']}  {row['state']}  {row['role']}" for row in data[kind]]
    elif "items" in data and document["command"] == "gaps":
        out += [f"{row['id']}  {row['title']}: {'; '.join(row['gaps'])}" for row in data["items"]]
        out.append(f"total: {data['total']}" + (f", {data['more']} more not shown" if data["more"] else ""))
    elif "items" in data:
        out += [f"{row['id']}  {row['kind']}  {row['state'] or row['standing']}  {row['status']}  {row['title']}"
                for row in data["items"]]
        out.append(f"total: {data['total']}" + (f", {data['more']} more not shown" if data["more"] else ""))
    return "\n".join(out) + "\n"


def _emit(out):
    sys.stdout.flush()
    sys.stdout.buffer.write(out.encode("utf-8"))
    sys.stdout.buffer.flush()


def _fail(command, code, message, as_json, private=False, nearest=()):
    document = contract.failure(command, code, message, nearest=nearest, private=private)
    if as_json:
        _emit(dumps(document))
    else:
        print(f"goals: {message}", file=sys.stderr)
    return contract.exit_of(document)


def _print(document, code, as_json):
    if as_json:
        _emit(dumps(document))
    elif document["ok"]:
        _emit(text_of(document))
    else:
        for said in [document["error"]["message"], *document["error"]["problems"]]:
            print(f"goals: {said}", file=sys.stderr)
    return code


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in argv
    try:
        args = parser().parse_args(argv)
    except Unreadable:
        # the message repeats no value the caller typed
        made_out = next((word for word in argv if word in COMMANDS), "unknown")
        return _fail(made_out, "unknown-argument", "the command line cannot be read: see goals --help", as_json)
    except SystemExit as stop:      # --help
        return stop.code or 0
    command, as_json = args.command, getattr(args, "json", False)
    try:
        if command in ("outcome", "issue"):
            return phasecmd.form(command, args)
        if command == "phase":
            return phasecmd.run(args)
        if command == "describe":
            _emit(dumps(describe.build()) if as_json else _describe_text(describe.build()))
            return 0
        if command == "template":
            document, code = template.answer(args.kind)
            return _print(document, code, as_json)
        if command == "scenarios":
            from . import scenarios
            document, code = scenarios.answer(scenarios.run_all())
            return _print(document, code, as_json)
        overlay = context.load(context.resolve(args.context, os.environ))
        private = args.data is not None or overlay.used
        try:
            as_of = serve.as_of_date(getattr(args, "as_of", None))
        except serve.Refusal as refusal:
            return _fail(command, refusal.code, str(refusal), as_json, private)
        try:
            library = serve.Library(args.data if args.data is not None else DATA, private, as_of)
        except store.DataFolderError as error:
            return _fail(command, "bad-input", str(error), as_json, private)
        extra = list(overlay.notes)
        if command == "catalogue":
            document, incomplete = catalogue.build(library)
            _emit(dumps(document) if as_json else "".join(f"{row['id']}  {row['kind']}  {row['status']}  {row['title']}\n"
                                                          for row in document["items"]))
            for note in library.folder_notes() + extra:
                print(f"goals: note: {note}", file=sys.stderr)
            return 3 if incomplete or overlay.problem else 0
        if command == "check":
            document, code = checkcmd.run(library.store.root, list(args.catalogue), as_of, private)
            return _print(document, code, as_json)
        snaps = snapshot.load(getattr(args, "catalogue", []) or [])
        overlay.add_snapshots(snaps)
        if command in ("add", "approve", "reject"):
            if command == "add":
                document, code = intake.run(library, args.data, args.kind, args.files, args.date, snaps)
            else:
                document, code = decide.run(library, args.data, command, args.id, args.by, args.date,
                                            getattr(args, "reason", None), overlay=overlay)
        elif command == "authorities":
            try:
                document, incomplete = export.authorities(library, args.target, snaps)
            except serve.Refusal as refusal:
                document = contract.failure(command, refusal.code, str(refusal), private=library.private)
                incomplete = False
            code = contract.exit_of(document, incomplete)
            if getattr(args, "document", False) and document["ok"]:
                _emit(dumps(document["data"]))
                return code
        else:
            arguments = {"id": getattr(args, "id", None), "section": getattr(args, "section", None),
                         "kind": getattr(args, "kind", None), "level": getattr(args, "level", None),
                         "state": getattr(args, "state", None), "query": getattr(args, "query", None),
                         "limit": _limit(getattr(args, "limit", None))}
            document, code = serve.run(library, command, snaps=snaps, **arguments)
        if document["ok"]:
            contract.add_notes(document, extra)
            code = 3 if code == 0 and overlay.problem else code
        return _print(document, code, as_json)
    except BrokenPipeError:
        return 0
    except Exception:
        # whatever it is, no traceback reaches standard output: the detail is on standard error only
        traceback.print_exc(file=sys.stderr)
        return _fail(command, "internal", "an internal fault; the detail is on standard error", as_json)


def _describe_text(found):
    lines = [f"{found['library']} {found['version']}: {found['title']}", "commands:"]
    lines += [f"  {' '.join(command['example'])}" for command in found["commands"]]
    return "\n".join(lines) + "\n"
