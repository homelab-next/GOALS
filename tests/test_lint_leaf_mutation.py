"""Every leaf of every record of the clean folder, changed one at a time (a new value, a wrong type, the key or entry
deleted), must be refused or noted by the checker, or sit on the short allow-list below with its reason."""
import copy
import json
import os
import unittest

from goalslib import lint
from . import lintdata as L


def leaves(value, path=()):
    """Every path to a leaf: a scalar, an empty container, or any entry (a key or a list item) that can be deleted."""
    if isinstance(value, dict) and value:
        for k in sorted(value):
            yield from leaves(value[k], path + (k,))
    elif isinstance(value, list) and value:
        for i in range(len(value)):
            yield from leaves(value[i], path + (i,))
    else:
        yield path


def get(rec, path):
    for p in path:
        rec = rec[p]
    return rec


def new_value(old):
    if isinstance(old, bool):
        return not old
    if isinstance(old, int):
        return old + 1
    if isinstance(old, str):
        return old + "~"
    if old is None:
        return "x"
    return ["x"] if isinstance(old, dict) else {"x": 1}


def wrong_type(old):
    if isinstance(old, str):
        return 7
    if isinstance(old, bool):
        return "true"
    if isinstance(old, int):
        return "1"
    if old is None:
        return 5
    return "x"


def apply(rec, path, how):
    parent = get(rec, path[:-1])
    last = path[-1]
    if how == "delete":
        del parent[last]
        return
    old = parent[last]
    parent[last] = new_value(old) if how == "change" else wrong_type(old)


# The allow-list: a record kind, a path pattern (list indexes written as *), the mutation and why the checker cannot know.
# A decision's `by` and free `reason` are text a person typed that no other record repeats.
def allowed(sub, path, how, rec):
    pat = ".".join("*" if isinstance(p, int) else p for p in path)
    if sub == "decisions" and pat in ("by", "reason") and how == "change":
        return "a person's name or free reason: no other record says what it was"
    if how == "delete" and len(path) == 1 and path[0] in ("defaults", "gap_notes", "catalogue", "item_sha256") \
            and rec.get(path[0]) in ([], None):
        return "an optional key left out reads as its empty value (family ruling R4), so nothing differs"
    if sub == "authorities" and how == "delete" and pat == "defaults.*" and rec["defaults"][path[1]] == L.DEFAULT_DELEGABLE:
        return "the row for a delegable false that a person may have given outright: the record cannot say which"
    return None


class LeafMutation(unittest.TestCase):
    def test_every_leaf_is_covered_or_allow_listed(self):
        work = L.tmp(self)
        folder = os.path.join(work, "f")
        recs = L.clean(folder)
        snap = os.path.join(work, "s.json")
        L.write_snapshot(snap)
        self.assertEqual(lint.check_folder(folder, [snap]), ([], []))
        missed, tried, used = [], 0, {}
        for sub, items in recs.items():
            for rid, rec in items.items():
                target = os.path.join(folder, sub, rid + ".json")
                for path in leaves(rec):
                    for how in ("change", "type", "delete"):
                        mutant = copy.deepcopy(rec)
                        try:
                            apply(mutant, path, how)
                        except (KeyError, IndexError):
                            continue
                        with open(target, "w", encoding="utf-8") as fh:
                            json.dump(mutant, fh, sort_keys=True)
                        got = lint.check_folder(folder, [snap])
                        tried += 1
                        if got == ([], []):
                            why = allowed(sub, path, how, rec)
                            if why:
                                used[why] = used.get(why, 0) + 1
                            else:
                                missed.append((sub, rid, ".".join(map(str, path)), how))
                with open(target, "w", encoding="utf-8") as fh:
                    json.dump(rec, fh, sort_keys=True)
        self.assertGreater(tried, 600)
        self.assertEqual(missed, [])
        self.assertLessEqual(len(used), 3, "the allow-list is short")

    def test_the_allow_list_entries_really_are_undetectable(self):
        work = L.tmp(self)
        folder = os.path.join(work, "f")
        recs = L.clean(folder)
        rec = recs["decisions"]["DEC-0002"]
        for field in ("by", "reason"):
            mutant = dict(rec, **{field: rec[field] + "~"})
            with open(os.path.join(folder, "decisions", "DEC-0002.json"), "w", encoding="utf-8") as fh:
                json.dump(mutant, fh)
            self.assertEqual(lint.check_folder(folder), ([], []), field)

    def test_every_leaf_of_the_body_file_is_covered(self):
        work = L.tmp(self)
        folder = os.path.join(work, "f")
        L.clean(folder)
        path = os.path.join(folder, "documents", L.BODY_NAME)
        for data in (L.BODY + b"x", L.BODY[:-1], L.BODY.replace(b"year", b"week"), b""):
            with open(path, "wb") as fh:
                fh.write(data)
            self.assertTrue(lint.check_folder(folder)[0], data)


if __name__ == "__main__":
    unittest.main()
