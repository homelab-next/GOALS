"""The checker (goalslib/lint.py) against a hand-built clean folder and one-break mutations of it, one per invariant."""
import contextlib
import copy
import io
import json
import os
import pathlib
import subprocess
import sys
import unittest

from goalslib import lint
from . import lintdata as L

REPO = pathlib.Path(__file__).resolve().parents[1]
ASOF = L.AS_OF


class Base(unittest.TestCase):
    def setUp(self):
        self.work = L.tmp(self)
        self.count = 0

    def folder(self, recs, body=L.BODY):
        self.count += 1
        path = os.path.join(self.work, f"f{self.count}")
        L.write(path, recs, body)
        return path

    def lint(self, recs, cats=(), body=L.BODY):
        return lint.check_folder(self.folder(recs, body), cats)

    def snap(self, doc=None):
        self.count += 1
        path = os.path.join(self.work, f"s{self.count}.json")
        L.write_snapshot(path, doc)
        return path


def codes(lines):
    return {x.split(" ", 1)[0] for x in lines}


def edit(sub, rid, fn, reseal=False):
    def go(recs):
        out = L.mutated(recs, sub, rid, fn)
        if reseal:
            L.seal(out[sub][rid])
        return out
    return go


def setkey(key, value):
    return lambda r: r.__setitem__(key, value)


def delkey(key):
    return lambda r: r.pop(key)


class Clean(Base):
    def test_the_clean_folder_is_clean(self):
        self.assertEqual(self.lint(L.records()), ([], []))

    def test_the_clean_folder_is_clean_with_its_snapshot(self):
        self.assertEqual(self.lint(L.records(), [self.snap()]), ([], []))

    def test_the_clean_folder_is_clean_with_an_as_of(self):
        self.assertEqual(lint.check_folder(self.folder(L.records()), (), ASOF), ([], []))

    def test_states_and_flags_of_the_clean_folder(self):
        path = self.folder(L.records())
        got = {k: (v["state"], v["flags"]) for k, v in lint.derive_states(path, ASOF).items()}
        self.assertEqual(got, {k: (a, b) for k, (a, b) in L.STATES.items()})

    def test_without_an_as_of_no_flag_is_shown(self):
        got = lint.derive_states(self.folder(L.records()))
        self.assertTrue(all(v["flags"] == [] for v in got.values()))
        self.assertEqual({k: v["state"] for k, v in got.items()}, {k: a for k, (a, _) in L.STATES.items()})

    def test_the_gaps_of_the_clean_folder(self):
        path = self.folder(L.records())
        self.assertEqual(lint.derive_gaps(path, ASOF), sorted(L.GAPS, key=lambda g: (g["id"] is None, g["id"] or "", g["gap"])))

    def test_without_an_as_of_the_dated_gaps_are_not_listed(self):
        got = lint.derive_gaps(self.folder(L.records()))
        self.assertFalse([g for g in got if "lapsed" in g["gap"] or "review-due" in g["gap"] or "not yet valid" in g["gap"]])
        self.assertEqual(len(got), len(L.GAPS) - 3)

    def test_a_folder_that_is_not_there_cannot_be_read(self):
        with self.assertRaises(lint.FolderUnreadable):
            lint.check_folder(os.path.join(self.work, "nothing"))
        with self.assertRaises(lint.FolderUnreadable):
            lint.derive_states(os.path.join(self.work, "nothing"))

    def test_an_empty_folder_is_noted_not_refused(self):
        os.makedirs(os.path.join(self.work, "empty"))
        problems, notes = lint.check_folder(os.path.join(self.work, "empty"))
        self.assertEqual(problems, [])
        self.assertEqual(len(notes), 1)
        self.assertEqual([g["gap"] for g in lint.derive_gaps(os.path.join(self.work, "empty"))],
                         sorted(f"level {x} has no records" for x in ("strategic", "operational", "tactical")))

    def test_a_bad_as_of_is_a_problem(self):
        problems, _ = lint.check_folder(self.folder(L.records()), (), "2026-13-01")
        self.assertEqual(codes(problems), {"G23"})
        with self.assertRaises(ValueError):
            lint.derive_states(self.folder(L.records()), "yesterday")


class Fold(unittest.TestCase):
    def test_the_order_of_steps(self):
        self.assertEqual(lint.fold_line("a​b\tc\u0000d  e"), "ab cd e")
        self.assertEqual(lint.fold_line("ﬁ"), "fi")
        self.assertEqual(lint.fold_line("x" * 1500), "x" * 1000)

    def test_canonical_json_and_its_hash(self):
        self.assertEqual(lint.canonical({"b": 1, "a": "é"}), '{"a":"é","b":1}')
        self.assertEqual(lint.sha({"b": 1, "a": "é"}), L.sha({"a": "é", "b": 1}))
        self.assertEqual(lint.sha("abc"), "6cc43f858fbb763301637b5af970e2a46b46f461f27e5a0f41e009c59b827b25")


def _dup(recs):
    out = copy.deepcopy(recs)
    out["documents"]["DOC-0099"] = copy.deepcopy(out["documents"]["DOC-0004"])
    return out


def _two_replace(recs):
    out = L.mutated(recs, "documents", "DOC-0002", setkey("replaces", "DOC-0003"))
    L.seal(out["documents"]["DOC-0002"])
    return out


def _cycle(recs):
    out = copy.deepcopy(recs)
    out["documents"]["DOC-0003"]["replaces"] = "DOC-0004"
    L.seal(out["documents"]["DOC-0003"])
    return out


def _objective_cycle(recs):
    out = copy.deepcopy(recs)
    out["objectives"]["OBJ-0001"]["parent_objective"] = "OBJ-0002"
    L.seal(out["objectives"]["OBJ-0001"])
    return out


def _body(data):
    return lambda recs: (recs, data)


def _body_rec(change):
    """A change of the body file and a document record re-sealed to match it, to test the body rule alone."""
    def go(recs):
        out = copy.deepcopy(recs)
        return out, change
    return go


def _decisions_over(n):
    return lambda r: r.__setitem__("decisions", [{"library": "clear", "gate": "approve", "scope": f"s{i}"} for i in range(n)])


def _checked_other_item(recs):
    out = copy.deepcopy(recs)
    out["authorities"]["AUT-0001"]["decisions"][1]["scope"] = "hunt:T1053.005"
    L.seal(out["authorities"]["AUT-0001"])
    return out


# (name, mutation, code, "hard" or "note")
def _cases():
    c = []
    add = lambda name, fn, code, kind="hard": c.append((name, fn, code, kind))
    for sub, rid, code in (("documents", "DOC-0001", "G01"), ("objectives", "OBJ-0001", "G02"), ("lines", "LOE-0001", "G03"),
                           ("authorities", "AUT-0001", "G04"), ("decisions", "DEC-0001", "G05")):
        add(f"{code} id shape", edit(sub, rid, setkey("id", rid[:4] + "1")), code)
        add(f"{code} id is not the file name", edit(sub, rid, setkey("id", rid[:4] + "0099")), code)
    add("G01 duplicate id in two files", _dup, "G01")
    for sub, rid, code, field in (("documents", "DOC-0001", "G06", "title"), ("objectives", "OBJ-0001", "G07", "statement"),
                                  ("lines", "LOE-0001", "G08", "name"), ("authorities", "AUT-0001", "G09", "role")):
        add(f"{code} content hash", edit(sub, rid, setkey(field, "another text")), code)
        add(f"{code} hash set to another", edit(sub, rid, setkey("content_hash", "0" * 64)), code)
    for sub, rid in (("documents", "DOC-0001"), ("objectives", "OBJ-0001"), ("lines", "LOE-0001"),
                     ("authorities", "AUT-0001"), ("decisions", "DEC-0001")):
        for word in ("state", "trust_status", "stale"):
            add(f"G10 {sub} holds {word}", edit(sub, rid, setkey(word, "x")), "G10")
    add("G10 nested computed field", edit("objectives", "OBJ-0001", lambda r: r["measures"][0].__setitem__("state", "x")), "G10")
    add("G12 stale decision", edit("documents", "DOC-0001", setkey("issuer", "Someone else"), True), "G12", "note")
    add("G12 decision names nothing", edit("decisions", "DEC-0001", setkey("target", "DOC-0777")), "G12")
    add("G12 decision names a decision", edit("decisions", "DEC-0001", setkey("target", "DEC-0002")), "G12")
    add("G12 decision hash not hex", edit("decisions", "DEC-0001", setkey("target_sha256", "abc")), "SCHEMA")
    add("G14 reject without reason", edit("decisions", "DEC-0002", setkey("reason", None)), "G14")
    add("G14 reject blank reason", edit("decisions", "DEC-0002", setkey("reason", " ")), "G14")
    add("G14 approve with a reason", edit("decisions", "DEC-0001", setkey("reason", "why")), "G14")
    add("G14 no by", edit("decisions", "DEC-0001", delkey("by")), "SCHEMA")
    add("G14 blank by", edit("decisions", "DEC-0001", setkey("by", "  ")), "SCHEMA")
    add("G14 no date", edit("decisions", "DEC-0001", delkey("date")), "SCHEMA")
    add("G14 unknown decision word", edit("decisions", "DEC-0001", setkey("decision", "accept")), "SCHEMA")
    add("G18 more than 20 gap notes", edit("objectives", "OBJ-0003", lambda r: r["gap_notes"].extend(["n"] * 20), True), "G18")
    add("G19 gap note over 1000", edit("objectives", "OBJ-0003", lambda r: r["gap_notes"].append("x" * 1001), True), "G19")
    add("G19 statement over 1000", edit("objectives", "OBJ-0001", setkey("statement", "x" * 1001), True), "G19")
    add("G19 measure name over 1000", edit("objectives", "OBJ-0001", lambda r: r["measures"][0].__setitem__("name", "x" * 1001), True), "G19")
    add("G19 text not folded", edit("documents", "DOC-0002", setkey("title", " two  spaces "), True), "G19", "note")
    add("G19 text not in NFKC", edit("documents", "DOC-0002", setkey("title", "ﬁle"), True), "G19", "note")
    add("G20 text imitates a placeholder", edit("objectives", "OBJ-0001", setkey("statement", "[withheld: instruction]"), True),
        "G20", "note")
    add("G23 valid_from after valid_until", edit("authorities", "AUT-0002", setkey("valid_from", "2026-07-01"), True), "G23")
    add("G23 date shape", edit("documents", "DOC-0001", setkey("issued", "10/01/2025"), True), "SCHEMA")
    add("G23 impossible date", edit("documents", "DOC-0001", setkey("review_date", "2026-02-30"), True), "SCHEMA")
    add("G23 time in a date", edit("documents", "DOC-0001", setkey("created", "2026-01-05T10:00:00Z"), True), "SCHEMA")
    add("G33 defaults row says false, record says true", edit("authorities", "AUT-0001", setkey("delegable", True), True), "G33")
    add("G33 defaults row in other words", edit("authorities", "AUT-0001", lambda r: r["defaults"].append("made up"), True),
        "G33", "note")
    add("G33 expected gap note missing", edit("objectives", "OBJ-0004", setkey("gap_notes", []), True), "G33", "note")
    add("G33 gap note not shown by the record", edit("objectives", "OBJ-0001", setkey("gap_notes", ["objective has no measure"]), True),
        "G33", "note")
    add("G33 other level without its gap note", edit("documents", "DOC-0002", setkey("level", "other"), True), "G33", "note")
    add("G33 empty title without its gap note", edit("documents", "DOC-0002", setkey("title", ""), True), "G33", "note")
    add("G33 no role without its gap note", edit("authorities", "AUT-0002", setkey("role", ""), True), "G33", "note")
    add("G34 tab in a title", edit("documents", "DOC-0002", setkey("title", "a\tb"), True), "G34")
    add("G34 newline in a statement", edit("objectives", "OBJ-0001", setkey("statement", "a\nb"), True), "G34")
    add("G34 zero width space in a role", edit("authorities", "AUT-0001", setkey("role", "a​b"), True), "G34")
    add("G34 control character in a gap note", edit("objectives", "OBJ-0003", lambda r: r["gap_notes"].append("a\x07b"), True), "G34")
    add("G34 newline in a reason", edit("decisions", "DEC-0002", setkey("reason", "a\nb")), "G34")
    add("G36 replaces nothing (a note: the record may be added later)", edit("documents", "DOC-0004", setkey("replaces", "DOC-0777"), True), "G36", "note")
    add("G36 replaces itself", edit("documents", "DOC-0004", setkey("replaces", "DOC-0004"), True), "G36")
    add("G36 replaces another kind", edit("documents", "DOC-0004", setkey("replaces", "OBJ-0001"), True), "G36")
    add("G36 replaces makes a cycle", _cycle, "G36")
    add("G36 two records replace one", _two_replace, "NOTE", "note")
    add("G37 51 measures", edit("objectives", "OBJ-0001", lambda r: r.__setitem__("measures", r["measures"] * 51), True), "G37")
    add("G37 51 objectives in a line", edit("lines", "LOE-0001", lambda r: r.__setitem__("objectives", [f"OBJ-{i:04d}" for i in range(1, 52)]), True), "G37")
    add("G37 51 decision entries", edit("authorities", "AUT-0002", _decisions_over(51), True), "G37")
    add("G37 101 defaults", edit("authorities", "AUT-0002", lambda r: r.__setitem__("defaults", ["d"] * 101), True), "G37")
    add("G40 checked without a catalogue object", edit("authorities", "AUT-0001", setkey("catalogue", None), True), "G40")
    add("G40 checked without an item hash", edit("authorities", "AUT-0001", setkey("item_sha256", None), True), "G40")
    add("G40 checked, no reference to that library",
        edit("authorities", "AUT-0001", lambda r: r["decisions"][1].__setitem__("scope", "plain text"), True), "G40")
    add("G41 unchecked with an item hash", edit("authorities", "AUT-0004", setkey("item_sha256", "0" * 64), True), "G41")
    add("G41 unchecked with a catalogue and no row",
        edit("authorities", "AUT-0004", lambda r: (r.__setitem__("catalogue", {"library": "clear", "version": "1", "content_sha256": "0" * 64}),
                                                    r.__setitem__("defaults", [])), True), "G41")
    add("G41 unchecked reference with no row", edit("authorities", "AUT-0004", setkey("defaults", []), True), "G41", "note")
    add("G41 reference without the flag", edit("authorities", "AUT-0004", lambda r: [r.pop(k) for k in ("references_checked", "catalogue", "item_sha256")], True), "G41", "note")
    add("G45 a gate that is not a family gate", edit("authorities", "AUT-0001", lambda r: r["decisions"][0].__setitem__("gate", "auto"), True), "G45")
    add("G45 a gate in other case", edit("authorities", "AUT-0001", lambda r: r["decisions"][0].__setitem__("gate", "Approve"), True), "G45")
    add("G45 a decision entry with another key", edit("authorities", "AUT-0001", lambda r: r["decisions"][0].__setitem__("who", "x"), True), "SCHEMA")
    add("REF parent objective cycle", _objective_cycle, "REF")
    add("SCHEMA wrong schema", edit("documents", "DOC-0001", setkey("schema", "goals-line/1")), "SCHEMA")
    add("SCHEMA missing key", edit("documents", "DOC-0001", delkey("issuer"), True), "SCHEMA")
    add("SCHEMA wrong type", edit("documents", "DOC-0001", setkey("issuer", 5), True), "SCHEMA")
    add("SCHEMA delegable as text", edit("authorities", "AUT-0002", setkey("delegable", "false"), True), "SCHEMA")
    add("SCHEMA measure with another key", edit("objectives", "OBJ-0001", lambda r: r["measures"][0].__setitem__("extra", "x"), True), "SCHEMA")
    add("SCHEMA unknown key", edit("documents", "DOC-0001", setkey("extra", "x")), "NOTE", "note")
    add("SCHEMA missing key named by a gap note", edit("documents", "DOC-0002", lambda r: (r.pop("issuer"), r.__setitem__("gap_notes", ["required field missing: issuer"])), True), "NOTE", "note")
    add("NOTE unknown level is kept", edit("documents", "DOC-0002", setkey("level", "grand"), True), "NOTE", "note")
    add("NOTE unknown library token", edit("authorities", "AUT-0002", lambda r: r["decisions"][0].__setitem__("library", "nolib"), True), "NOTE", "note")
    add("NOTE review before issue", edit("documents", "DOC-0002", setkey("review_date", "2024-01-01"), True), "NOTE", "note")
    add("G06 body hash set with no body file", edit("documents", "DOC-0002", setkey("body_sha256", "0" * 64), True), "G06")
    add("G06 body hash is not the body's", edit("documents", "DOC-0001", setkey("body_sha256", "0" * 64), True), "G06")
    add("G06 body changed", _body(b"another body\n"), "G06")
    add("G34 control character in the body", _body_ok(b"a\x07b\n"), "G34")
    add("G34 tab in the body", _body_ok(b"a\tb\n"), "G34")
    add("G34 format character in the body", _body_ok("a​b\n".encode()), "G34")
    add("G19 body over 100000 bytes and a final line feed", _body_ok(b"x" * 100002), "G19")
    add("FILE body not UTF-8", _body_ok(b"\xff\xfe\n"), "FILE")
    add("FILE body missing", _body(None), "FILE")
    add("FILE body_file with a path", edit("documents", "DOC-0001", setkey("body_file", "../x.md"), True), "FILE")
    add("NOTE body_file by another name", edit("documents", "DOC-0001", setkey("body_file", "other.md"), True), "FILE")
    add("NOTE body file no record names", edit("documents", "DOC-0001", lambda r: (r.__setitem__("body_file", None), r.__setitem__("body_sha256", None)), True), "NOTE", "note")
    add("NOTE a body without its hash", edit("documents", "DOC-0001", setkey("body_sha256", None), True), "NOTE", "note")
    return c


def _body_ok(data):
    """A body file changed together with its hash in the record, so only the body's own rule can fire."""
    def go(recs):
        out = copy.deepcopy(recs)
        import hashlib
        out["documents"]["DOC-0001"]["body_sha256"] = hashlib.sha256(data).hexdigest()
        L.seal(out["documents"]["DOC-0001"])
        return out, data
    return go


class OneBreak(Base):
    def test_each_invariant_fires_on_its_one_break(self):
        for name, fn, code, kind in _cases():
            with self.subTest(name):
                got = fn(L.records())
                recs, body = got if isinstance(got, tuple) else (got, L.BODY)
                path = self.folder(recs, body)
                problems, notes = lint.check_folder(path)
                if kind == "hard":
                    self.assertIn(code, codes(problems), (problems, notes))
                else:
                    self.assertEqual(problems, [], problems)
                    self.assertIn(code, codes(notes), notes)

    def test_there_is_a_case_for_every_checkable_invariant(self):
        have = {code for _, _, code, _ in _cases()}
        for g in ("G01", "G02", "G03", "G04", "G05", "G06", "G07", "G08", "G09", "G10", "G12", "G14", "G18", "G19", "G20",
                  "G23", "G33", "G34", "G36", "G37", "G40", "G41", "G45"):
            self.assertIn(g, have)

    def test_a_decision_binds_to_the_whole_record_hash_only(self):
        """One definition (the reconciliation's ruling): the hash of the whole record over the keys its schema defines. The
        content hash and the hash of every key (an unknown one too) are two other values: the decision is stale."""
        for other in (lambda r: r["content_hash"], lambda r: L.sha({**r, "extra": 1})):
            recs = copy.deepcopy(L.records())
            recs["decisions"]["DEC-0001"]["target_sha256"] = other(recs["documents"]["DOC-0001"])
            path = self.folder(recs)
            problems, notes = lint.check_folder(path)
            self.assertEqual(problems, [])
            self.assertEqual(codes(notes), {"G12"})
            self.assertEqual(lint.derive_states(path)["DOC-0001"]["state"], "draft")

    def test_the_content_hash_is_over_the_content_fields_only(self):
        """An all-fields hash (the id, the date written, the notes in it) is not accepted."""
        recs = copy.deepcopy(L.records())
        rec = recs["documents"]["DOC-0004"]
        rec["content_hash"] = L.sha({k: v for k, v in rec.items() if k != "content_hash"})
        self.assertEqual(codes(lint.check_folder(self.folder(recs))[0]), {"G06"})
        for kind, rid in (("documents", "DOC-0001"), ("objectives", "OBJ-0001"), ("lines", "LOE-0001"), ("authorities", "AUT-0001")):
            a, b = copy.deepcopy(L.records()), copy.deepcopy(L.records())
            b[kind][rid]["id"], b[kind][rid]["created"] = "X", "2020-02-02"     # not content: the same hash
            self.assertEqual(L.seal(a[kind][rid])["content_hash"], L.seal(b[kind][rid])["content_hash"])

    def test_a_reference_to_a_record_that_is_not_stored_is_a_gap_never_a_problem(self):
        for sub, rid, key, kind, what in (("objectives", "OBJ-0001", "parent_document", "document", "objective"),
                                           ("objectives", "OBJ-0001", "parent_objective", "objective", "objective"),
                                           ("authorities", "AUT-0001", "issued_by", "document", "authority")):
            recs = edit(sub, rid, setkey(key, kind[:3].upper() + "-0777"), True)(L.records())
            path = self.folder(recs)
            self.assertEqual(lint.check_folder(path)[0], [])
            want = f"{what} names missing {kind} {kind[:3].upper()}-0777"
            self.assertIn({"id": rid, "kind": what, "gap": want}, lint.derive_gaps(path, ASOF))

    def test_a_record_another_replaces_has_no_gaps_and_counts_for_no_other_gap(self):
        gaps = lint.derive_gaps(self.folder(L.records()), ASOF)
        self.assertFalse([g for g in gaps if g["id"] in ("OBJ-0004", "DOC-0003")])
        recs = copy.deepcopy(L.records())
        recs["objectives"]["OBJ-0005"]["replaces"] = None
        L.seal(recs["objectives"]["OBJ-0005"])
        recs["objectives"]["OBJ-0001"]["replaces"] = "OBJ-0002"
        L.seal(recs["objectives"]["OBJ-0001"])
        # OBJ-0001 is the only live objective of DOC-0001 once OBJ-0002 is replaced: DOC-0001 keeps its objective
        self.assertFalse([g for g in lint.derive_gaps(self.folder(recs), ASOF) if g["id"] == "DOC-0001" and "no objective" in g["gap"]])
        recs["objectives"]["OBJ-0001"]["replaces"] = None
        recs["objectives"]["OBJ-0002"]["replaces"] = "OBJ-0001"
        gone = lint.derive_gaps(self.folder(recs), ASOF)
        self.assertFalse([g for g in gone if g["id"] == "OBJ-0001"])

    def test_the_conflicts_of_one_authority_are_cut_at_twenty(self):
        recs = copy.deepcopy(L.records())
        for n in range(6, 30):
            recs["authorities"][f"AUT-{n:04d}"] = L.authority(n, f"Role {n}", [("clear", "approve", "containment of a host")])
        got = [g for g in lint.derive_gaps(self.folder(recs), ASOF) if g["id"] == "AUT-0001" and g["gap"].startswith("conflict")]
        self.assertEqual(len(got), 20)
        self.assertEqual(got[-1]["gap"], "conflict: AUT-0001 and AUT-0024 cover (library, gate, scope) with different roles")

    def test_an_unknown_key_changes_no_hash_and_no_state(self):
        recs = L.mutated(L.records(), "documents", "DOC-0001", setkey("extra", "x"))
        path = self.folder(recs)
        problems, notes = lint.check_folder(path)
        self.assertEqual(problems, [])
        self.assertEqual(lint.derive_states(path)["DOC-0001"]["state"], "approved-stated")

    def test_a_stale_decision_does_not_count(self):
        recs = L.mutated(L.records(), "documents", "DOC-0001", setkey("issuer", "Someone else"))
        L.seal(recs["documents"]["DOC-0001"])
        self.assertEqual(lint.derive_states(self.folder(recs))["DOC-0001"]["state"], "draft")

    def test_a_decision_on_a_superseded_record_does_not_lift_it(self):
        self.assertEqual(lint.derive_states(self.folder(L.records()))["DOC-0003"]["state"], "superseded")

    def test_the_later_date_wins_then_the_higher_number(self):
        st = lint.derive_states(self.folder(L.records()))
        self.assertEqual(st["OBJ-0001"]["state"], "approved-stated")   # approve is DEC-0005 (later date), reject DEC-0006
        self.assertEqual(st["OBJ-0002"]["state"], "rejected-stated")   # one date: DEC-0004 beats DEC-0003

    def test_a_decision_with_an_unknown_word_counts_for_nothing(self):
        recs = L.mutated(L.records(), "decisions", "DEC-0001", setkey("decision", "accept"))
        self.assertEqual(lint.derive_states(self.folder(recs))["DOC-0001"]["state"], "draft")

    def test_a_folder_with_a_record_of_another_name_is_noted(self):
        path = self.folder(L.records())
        with open(os.path.join(path, "documents", "README.txt"), "w") as fh:
            fh.write("x")
        problems, notes = lint.check_folder(path)
        self.assertEqual(problems, [])
        self.assertEqual(len(notes), 1)

    def test_a_file_that_is_not_json_is_a_problem(self):
        for text in ("{", "[]", '{"a": 1.5}', '{"a": 1, "a": 2}', "NaN"):
            with self.subTest(text):
                path = self.folder(L.records())
                with open(os.path.join(path, "objectives", "OBJ-0001.json"), "w") as fh:
                    fh.write(text)
                self.assertIn("FILE", codes(lint.check_folder(path)[0]))

    def test_a_record_that_is_a_link_is_a_problem(self):
        path = self.folder(L.records())
        os.remove(os.path.join(path, "objectives", "OBJ-0001.json"))
        os.symlink(os.path.join(path, "objectives", "OBJ-0002.json"), os.path.join(path, "objectives", "OBJ-0001.json"))
        self.assertIn("FILE", codes(lint.check_folder(path)[0]))

    def test_a_snapshot_that_holds_the_item_changed_is_stale(self):
        snap = L.snapshot(item_sha=L.sha("another"))
        problems, notes = self.lint(L.records(), [self.snap(snap)])
        self.assertIn("G40", codes(problems))          # the same snapshot with another item hash
        snap["content_sha256"] = L.sha("a later hunt snapshot")
        problems, notes = self.lint(L.records(), [self.snap(snap)])
        self.assertEqual(problems, [])
        self.assertTrue(any("stale" in n for n in notes), notes)

    def test_a_snapshot_that_lost_the_item_is_stale(self):
        snap = L.snapshot()
        snap["items"] = snap["items"][1:]
        snap["content_sha256"] = L.sha("later")
        problems, notes = self.lint(L.records(), [self.snap(snap)])
        self.assertEqual(problems, [])
        self.assertTrue(any("no longer in the hunt catalogue" in n for n in notes), notes)

    def test_a_snapshot_of_the_same_content_that_lost_the_item_is_a_problem(self):
        snap = L.snapshot()
        snap["items"] = snap["items"][1:]
        problems, _ = self.lint(L.records(), [self.snap(snap)])
        self.assertIn("G40", codes(problems))

    def test_two_references_that_match_are_not_one(self):
        recs = copy.deepcopy(L.records())
        recs["authorities"]["AUT-0001"]["decisions"][1]["scope"] = "hunt:T1003.001 and hunt:T1053.005"
        L.seal(recs["authorities"]["AUT-0001"])
        problems, _ = self.lint(recs, [self.snap()])
        self.assertIn("G40", codes(problems))

    def test_snapshots_that_cannot_be_read_are_noted(self):
        bad = os.path.join(self.work, "bad.json")
        with open(bad, "w") as fh:
            fh.write("{")
        problems, notes = self.lint(L.records(), [bad, os.path.join(self.work, "nothing.json"), {"schema": "x"}])
        self.assertEqual(problems, [])
        self.assertEqual(len(notes), 3)

    def test_an_unchecked_record_with_a_snapshot_of_its_library_is_noted(self):
        recs = copy.deepcopy(L.records())
        recs["authorities"]["AUT-0004"]["decisions"][0]["scope"] = "hunt:T1003.001"
        recs["authorities"]["AUT-0004"]["defaults"] = ["references: not checked (no catalogue for hunt)"]
        L.seal(recs["authorities"]["AUT-0004"])
        problems, notes = self.lint(recs, [self.snap()])
        self.assertEqual(problems, [])
        self.assertTrue(any("G42" in n for n in notes), notes)

    def test_a_conflict_is_between_different_roles_only(self):
        recs = L.mutated(L.records(), "authorities", "AUT-0005", setkey("role", "CHIEF OF  security"))
        L.seal(recs["authorities"]["AUT-0005"])
        self.assertFalse([g for g in lint.derive_gaps(self.folder(recs)) if g["gap"].startswith("conflict")])

    def test_a_superseded_authority_is_no_conflict(self):
        recs = copy.deepcopy(L.records())
        recs["authorities"]["AUT-0006"] = L.authority(6, "Head of operations", [("clear", "approve", "other")],
                                                      replaces="AUT-0005", defaults=[L.DEFAULT_DELEGABLE])
        self.assertFalse([g for g in lint.derive_gaps(self.folder(recs)) if g["gap"].startswith("conflict")])

    def test_a_line_is_no_gap_when_its_objective_is_there(self):
        recs = L.mutated(L.records(), "lines", "LOE-0002", setkey("objectives", ["OBJ-0003"]))
        L.seal(recs["lines"]["LOE-0002"])
        self.assertFalse([g for g in lint.derive_gaps(self.folder(recs)) if g["kind"] == "line"])

    def test_every_level_filled_leaves_no_level_gap(self):
        recs = copy.deepcopy(L.records())
        recs["objectives"]["OBJ-0006"] = L.objective(6, "Small step", "tactical", doc="DOC-0001", measures=["m"])
        self.assertFalse([g for g in lint.derive_gaps(self.folder(recs)) if g["kind"] == "level"])


class Cli(Base):
    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = lint.main(list(args))
        return code, out.getvalue()

    def test_exit_0_on_the_clean_folder(self):
        code, out = self.run_main("--data", self.folder(L.records()))
        self.assertEqual(code, 0)
        self.assertIn("0 problems, 0 notes", out)

    def test_exit_1_on_a_problem(self):
        code, out = self.run_main("--data", self.folder(edit("documents", "DOC-0001", setkey("title", "x"))(L.records())))
        self.assertEqual(code, 1)
        self.assertIn("problem: G06", out)

    def test_exit_3_on_notes_only(self):
        code, _ = self.run_main("--data", self.folder(edit("documents", "DOC-0001", setkey("extra", "x"))(L.records())))
        self.assertEqual(code, 3)

    def test_exit_2_on_a_folder_that_is_not_there(self):
        self.assertEqual(self.run_main("--data", os.path.join(self.work, "nothing"))[0], 2)

    def test_the_json_form_and_the_flags(self):
        snap = self.snap()
        code, out = self.run_main("--data", self.folder(L.records()), "--catalogue", snap, "--as-of", ASOF, "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {"ok": True, "problems": [], "notes": []})
        self.assertEqual(self.run_main("--data", self.folder(L.records()), "--as-of", "soon")[0], 1)

    def test_it_runs_as_a_module(self):
        done = subprocess.run([sys.executable, "-B", "-m", "goalslib.lint", "--data", self.folder(L.records()), "--json"],
                              cwd=str(REPO), capture_output=True, timeout=60,
                              env={"PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(REPO)})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(json.loads(done.stdout)["ok"])


# ---- answers --------------------------------------------------------------------------------------------------------

STATED_NOTE = "stated: this decision is a claim written in a file, not an authenticated record"


def envelope(command, data, notes=(), **more):
    doc = {"schema": "library-answer/1", "library": "goals", "version": "0.1.0", "command": command, "ok": True,
           "private": False, "trust": None, "data": data, "notes": list(notes), "cut": False}
    doc.update(more)
    return doc


def good_gaps_answer():
    items = {}
    for g in L.GAPS:
        if g["id"] is None:
            continue
        kind = g["kind"]
        items.setdefault(g["id"], {"id": g["id"], "kind": kind, "title": "t", "state": L.STATES[g["id"]][0],
                                   "level": "strategic", "gaps": []})["gaps"].append(g["gap"])
    return envelope("gaps", {"items": [items[k] for k in sorted(items)]},
                    notes=[STATED_NOTE, "level tactical has no records"])


class Answer(Base):
    def setUp(self):
        super().setUp()
        self.path = self.folder(L.records())

    def check(self, doc, as_of=ASOF):
        return lint.check_answer(doc, self.path, as_of)

    def test_a_right_gaps_answer_is_clean(self):
        self.assertEqual(self.check(good_gaps_answer()), [])
        self.assertEqual(self.check(json.dumps(good_gaps_answer())), [])

    def test_a_right_get_answer_is_clean(self):
        doc = envelope("get", {"id": "AUT-0002", "kind": "authority", "state": "approved-stated", "flags": ["lapsed"],
                               "gaps": [L.GAPS[1]["gap"]], "trust_status": "drafted"}, notes=[STATED_NOTE])
        self.assertEqual(self.check(doc), [])

    def test_a_state_that_is_not_derived(self):
        doc = good_gaps_answer()
        doc["data"]["items"][0]["state"] = "draft"
        self.assertIn("G11", codes(self.check(doc)))

    def test_a_flag_in_place_of_the_state(self):
        doc = envelope("get", {"id": "AUT-0002", "state": "lapsed"})
        self.assertIn("G11", codes(self.check(doc)))

    def test_flags_that_are_not_derived(self):
        doc = envelope("get", {"id": "AUT-0002", "state": "approved-stated", "flags": []}, notes=[STATED_NOTE])
        self.assertIn("G11", codes(self.check(doc)))

    def test_a_state_for_a_record_that_is_not_stored(self):
        doc = envelope("get", {"id": "DOC-0999", "state": "draft"})
        self.assertIn("G11", codes(self.check(doc)))

    def test_a_reserved_word(self):
        for word in ("approved", "rejected"):
            self.assertIn("G13", codes(self.check(envelope("get", {"id": "DOC-0001", "state": word}, notes=[STATED_NOTE]))))

    def test_a_stated_decision_without_the_word_stated(self):
        doc = good_gaps_answer()
        doc["notes"] = ["level tactical has no records"]
        self.assertIn("G13", codes(self.check(doc)))
        shown = envelope("get", {"decision": L.records()["decisions"]["DEC-0001"]}, notes=[])
        self.assertIn("G13", codes(self.check(shown)))

    def test_a_decision_shown_that_is_stale_needs_a_stale_note(self):
        recs = L.mutated(L.records(), "documents", "DOC-0001", setkey("issuer", "Someone else"))
        L.seal(recs["documents"]["DOC-0001"])
        path = self.folder(recs)
        dec = recs["decisions"]["DEC-0001"]
        self.assertIn("G27", codes(lint.check_answer(envelope("get", {"decision": dec}, notes=[STATED_NOTE]), path)))
        ok = envelope("get", {"decision": dec}, notes=[STATED_NOTE, "stale: the decision was written against a different version of the record"])
        self.assertEqual(lint.check_answer(ok, path), [])

    def test_trust_words(self):
        for word in ("reviewed", "tested"):
            self.assertIn("G15", codes(self.check(envelope("get", {"id": "DOC-0002", "trust_status": word}))))
        self.assertIn("G15", codes(self.check(envelope("get", {"id": "DOC-0002", "trust_status": "trusted"}))))

    def test_a_path_a_host_a_time(self):
        for text in (self.path + "/documents", os.path.expanduser("~") + "/x", "at 2026-12-08T10:11:12Z", "ran 10:11:12"):
            doc = good_gaps_answer()
            doc["notes"].append(text)
            self.assertTrue({"G35"} & codes(self.check(doc)), text)
        doc = good_gaps_answer()
        doc["notes"].append("on " + os.uname().nodename)
        self.assertTrue({"G35"} & codes(self.check(doc)) or len(os.uname().nodename) < 4)

    def test_the_envelope(self):
        for key in ("schema", "library", "version", "command", "ok", "private", "notes", "cut"):
            doc = good_gaps_answer()
            del doc[key]
            self.assertIn("G29", codes(self.check(doc)), key)
        for key, bad in (("ok", "yes"), ("notes", "x"), ("cut", 0), ("schema", "x")):
            doc = good_gaps_answer()
            doc[key] = bad
            self.assertIn("G29", codes(self.check(doc)), key)
        self.assertIn("G29", codes(self.check("[]")))
        self.assertIn("G29", codes(self.check("{")))

    def test_an_error_answer(self):
        doc = envelope("get", None, ok=False)
        del doc["data"]
        self.assertIn("G30", codes(self.check(doc)))
        doc["error"] = {"code": "unknown-id", "message": "no such record"}
        self.assertEqual(self.check(doc), [])

    def test_a_cut_is_counted(self):
        doc = good_gaps_answer()
        doc["cut"] = True
        self.assertIn("G31", codes(self.check(doc)))
        doc["data"]["more"] = 3
        self.assertEqual(self.check(doc), [])
        doc["cut"] = False
        self.assertIn("G37", codes(self.check(doc)))
        doc = good_gaps_answer()
        doc["notes"].append("cut: 2 measures not stored")
        self.assertIn("G37", codes(self.check(doc)))

    def test_the_gaps_an_answer_lists_equal_the_derived_ones(self):
        doc = good_gaps_answer()
        doc["data"]["items"][0]["gaps"].append("objective has no measure")
        self.assertIn("G11", codes(self.check(doc)))
        doc = good_gaps_answer()
        del doc["data"]["items"][-1]
        self.assertIn("G11", codes(self.check(doc)))
        doc = good_gaps_answer()
        doc["notes"] = [STATED_NOTE]
        self.assertIn("G11", codes(self.check(doc)))     # the level gap is gone

    def test_the_dated_gaps_are_not_expected_without_an_as_of(self):
        doc = good_gaps_answer()
        doc["data"]["items"] = [i for i in doc["data"]["items"] if i["id"] not in ("AUT-0002",)]
        for item in doc["data"]["items"]:
            item["gaps"] = [g for g in item["gaps"] if "review-due" not in g]
        self.assertEqual(self.check(doc, None), [])

    def test_withheld_text(self):
        for text in ("[withheld: nonsense]", "see [withheld: wipe] here"):
            doc = envelope("get", {"id": "DOC-0002", "state": "rejected-stated", "title": text}, notes=[STATED_NOTE])
            self.assertIn("G20", codes(self.check(doc)), text)
        doc = envelope("get", {"id": "DOC-0002", "state": "rejected-stated", "title": "[withheld: wipe]"}, notes=[STATED_NOTE])
        self.assertEqual(self.check(doc), [])

    def test_a_traceback_and_a_control_character(self):
        self.assertIn("G21", codes(self.check(envelope("get", {}, notes=["Traceback (most recent call last):"]))))
        self.assertIn("G34", codes(self.check(envelope("get", {}, notes=["a\x07b"]))))


# ---- exports --------------------------------------------------------------------------------------------------------

def _label(state):
    return "stated" if state == "approved-stated" else "draft"


def context_export():
    recs = L.records()
    docs, objs, lines = [], [], []
    for rid, r in sorted(recs["documents"].items()):
        st, flags = L.STATES[rid]
        docs.append({"id": rid, "level": r["level"], "title": r["title"], "issuer": r["issuer"], "issued": r["issued"],
                     "review_date": r["review_date"], "state": st, "flags": flags, "label": _label(st),
                     "objectives": sorted(o for o, x in recs["objectives"].items() if x["parent_document"] == rid)})
    for rid, r in sorted(recs["objectives"].items()):
        st, flags = L.STATES[rid]
        objs.append({"id": rid, "statement": r["statement"], "level": r["level"], "parent_document": r["parent_document"],
                     "parent_objective": r["parent_objective"], "measures": r["measures"], "state": st, "flags": flags,
                     "label": _label(st)})
    for rid, r in sorted(recs["lines"].items()):
        st, flags = L.STATES[rid]
        lines.append({"id": rid, "name": r["name"], "objectives": r["objectives"], "end_state": r["end_state"], "state": st,
                      "flags": flags, "label": _label(st)})
    return {"schema": "goals-context/1", "library": "strat2task", "version": "0.1.0", "generated": "2026-12-08",
            "as_of": "2026-12-08", "documents": docs, "objectives": objs, "lines": lines}


def authorities_export(library="all"):
    recs = L.records()

    def entry(rid):
        r = recs["authorities"][rid]
        st, flags = L.STATES[rid]
        conflicts = {"AUT-0001": ["AUT-0005"], "AUT-0005": ["AUT-0001"]}.get(rid, [])
        decisions = [d for d in r["decisions"] if library == "all" or d["library"] == library]
        return {"id": rid, "role": r["role"], "decisions": decisions, "valid_from": r["valid_from"],
                "valid_until": r["valid_until"], "delegable": r["delegable"], "state": st, "flags": flags,
                "label": _label(st), "references_checked": r.get("references_checked", False),
                "staleness": "not-known" if r.get("references_checked") else "not-applicable", "conflicts": conflicts}
    doc = {"schema": "goals-authorities/1", "library": library, "version": "0.1.0", "generated": "2026-12-08",
           "as_of": "2026-12-08", "validity_checked": True,
           "authorities": [entry("AUT-0001")], "lapsed": [entry("AUT-0002")], "not_yet_valid": [entry("AUT-0003")],
           "unapproved": [entry("AUT-0004"), entry("AUT-0005")], "superseded": []}
    if library != "all":
        keep = {a for a, r in recs["authorities"].items() if any(d["library"] == library for d in r["decisions"])}
        for key in ("authorities", "lapsed", "not_yet_valid", "unapproved", "superseded"):
            doc[key] = [e for e in doc[key] if e["id"] in keep]
    return doc


class Export(Base):
    def setUp(self):
        super().setUp()
        self.path = self.folder(L.records())

    def check(self, doc, as_of=ASOF):
        return lint.check_export(doc, self.path, as_of)

    def test_the_right_exports_are_clean(self):
        self.assertEqual(self.check(context_export()), [])
        self.assertEqual(self.check(authorities_export()), [])
        self.assertEqual(self.check(json.dumps(authorities_export())), [])

    def test_an_export_inside_an_answer(self):
        doc = envelope("authorities", authorities_export(), notes=[STATED_NOTE])
        self.assertEqual(self.check(doc), [])
        self.assertEqual(lint.check_answer(doc, self.path, ASOF), [])
        doc["notes"] = []
        self.assertIn("G13", codes(self.check(doc)))
        self.assertTrue(self.check(envelope("authorities", {"x": 1})))

    def test_a_for_filter(self):
        doc = authorities_export("assess")
        self.assertEqual(self.check(doc), [])                 # only AUT-0002 has an entry for assess, and only it is shown
        doc["unapproved"].append(authorities_export()["unapproved"][0])
        self.assertIn("G44", codes(self.check(doc)))          # not selected by --for

    def test_something_that_is_not_an_export(self):
        self.assertTrue(self.check({"schema": "x"}))
        self.assertTrue(self.check("["))

    def test_only_approved_stated_is_a_stated_claim(self):
        doc = context_export()
        doc["documents"][3]["state"] = "approved-stated"
        self.assertIn("G11", codes(self.check(doc)))
        doc = context_export()
        doc["documents"][0]["state"] = "draft"
        self.assertIn("G11", codes(self.check(doc)))
        doc = context_export()
        doc["documents"][1]["state"] = "rejected-stated"      # the record's own state is allowed beside the draft label
        self.assertEqual(self.check(doc), [])
        doc["documents"][1]["state"] = "superseded"
        self.assertIn("G11", codes(self.check(doc)))

    def test_context_entries(self):
        doc = context_export()
        doc["objectives"][0]["statement"] = "something else"
        self.assertIn("G11", codes(self.check(doc)))
        doc = context_export()
        doc["lines"][0]["extra"] = 1
        self.assertIn("G29", codes(self.check(doc)))
        doc = context_export()
        del doc["lines"][1]
        self.assertIn("G44", codes(self.check(doc)))
        doc = context_export()
        doc["documents"][0]["objectives"] = []
        self.assertIn("G11", codes(self.check(doc)))
        doc = context_export()
        doc["documents"][0]["title"] = "[withheld: instruction]"
        self.assertEqual(self.check(doc), [])
        doc["documents"][1]["title"] = "[withheld: bogus]"
        self.assertIn("G20", codes(self.check(doc)))

    def test_envelope_keys_of_an_export(self):
        for key in ("library", "version"):
            doc = context_export()
            del doc[key]
            self.assertIn("G29", codes(self.check(doc)))
        doc = context_export()
        doc["generated"] = "today"
        self.assertIn("G23", codes(self.check(doc)))

    def test_lapsed_not_yet_valid_and_unapproved_are_never_valid(self):
        for rid in ("AUT-0002", "AUT-0003", "AUT-0004", "AUT-0005"):
            doc = authorities_export()
            doc["lapsed"] = [e for e in doc["lapsed"] if e["id"] != rid]
            doc["unapproved"] = [e for e in doc["unapproved"] if e["id"] != rid]
            doc["not_yet_valid"] = [e for e in doc["not_yet_valid"] if e["id"] != rid]
            e = next(e for e in authorities_export()["lapsed"] + authorities_export()["not_yet_valid"]
                     + authorities_export()["unapproved"] if e["id"] == rid)
            doc["authorities"].append(e)
            self.assertIn("G47", codes(self.check(doc)), rid)

    def test_an_authority_in_the_wrong_apart_list(self):
        doc = authorities_export()
        doc["lapsed"].append(doc["unapproved"].pop(0) | {"id": "AUT-0003"})
        self.assertIn("G47", codes(self.check(doc)))      # not lapsed
        doc = authorities_export()
        doc["unapproved"].append(doc["authorities"].pop())
        self.assertIn("G47", codes(self.check(doc)))      # approved and valid
        doc = authorities_export()
        doc["authorities"].append(copy.deepcopy(doc["authorities"][0]))
        self.assertTrue(self.check(doc))

    def test_an_authority_missing_from_every_list(self):
        doc = authorities_export()
        doc["unapproved"].pop()
        self.assertIn("G44", codes(self.check(doc)))

    def test_nothing_is_lapsed_without_an_as_of(self):
        self.assertIn("G47", codes(self.check(authorities_export(), None)))

    def test_nothing_lowers_a_gate(self):
        doc = authorities_export()
        doc["authorities"][0]["decisions"][1]["gate"] = "approve"
        self.assertIn("G45", codes(self.check(doc)))
        doc = authorities_export()
        doc["authorities"][0]["decisions"][0]["gate"] = "none"
        self.assertIn("G45", codes(self.check(doc)))
        doc = authorities_export()
        doc["authorities"][0]["decisions"].pop()
        self.assertIn("G45", codes(self.check(doc)))

    def test_a_person_is_never_named(self):
        doc = authorities_export()
        doc["authorities"][0]["role"] = "J. Rivera"
        self.assertTrue({"G26", "G11"} <= codes(self.check(doc)))
        doc = context_export()
        doc["lines"][0]["end_state"] = "decided by J. Rivera"
        self.assertIn("G26", codes(self.check(doc)))

    def test_the_stored_values_are_exported(self):
        doc = authorities_export()
        doc["authorities"][0]["delegable"] = True
        doc["authorities"][0]["valid_from"] = "2020-01-01"
        self.assertEqual(len([p for p in self.check(doc) if p.startswith("G11")]), 2)
        doc = authorities_export()
        doc["lapsed"][0]["state"] = "draft"
        self.assertIn("G11", codes(self.check(doc)))


if __name__ == "__main__":
    unittest.main()
