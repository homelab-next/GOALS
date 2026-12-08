"""Computed state, flags, trust and conflicts (design 5, 6): derived from the records present, never read from a file."""
import unittest

from goalslib import state, store
from .records import authority, decision, document, line, objective, put
from .support import tmp


def derive(root, as_of=None):
    found = store.read(root)
    return state.derive(found, as_of)


class States(unittest.TestCase):
    def setUp(self):
        self.root = tmp(self)
        self.doc = document(1)
        put(self.root, self.doc)

    def test_no_decision_is_draft(self):
        self.assertEqual(derive(self.root).state["DOC-0001"], "draft")

    def test_an_approve_is_approved_stated_and_a_reject_rejected_stated(self):
        put(self.root, decision(1, self.doc))
        self.assertEqual(derive(self.root).state["DOC-0001"], "approved-stated")
        put(self.root, decision(2, self.doc, "reject", "2026-03-01"))
        self.assertEqual(derive(self.root).state["DOC-0001"], "rejected-stated")

    def test_the_later_date_wins_then_the_higher_number(self):
        put(self.root, decision(1, self.doc, "reject", "2026-03-01"))
        put(self.root, decision(2, self.doc, "approve", "2026-02-01"))
        d = derive(self.root)
        self.assertEqual((d.state["DOC-0001"], d.standing["DEC-0001"], d.standing["DEC-0002"]),
                         ("rejected-stated", "counts", "outweighed"))
        put(self.root, decision(3, self.doc, "approve", "2026-03-01"))
        d = derive(self.root)
        self.assertEqual((d.state["DOC-0001"], d.winner["DOC-0001"].id), ("approved-stated", "DEC-0003"))

    def test_a_decision_on_another_version_counts_for_nothing(self):
        put(self.root, decision(1, self.doc, sha="0" * 64))
        d = derive(self.root)
        self.assertEqual((d.state["DOC-0001"], d.standing["DEC-0001"], d.stale_decisions("DOC-0001")),
                         ("draft", "stale", ["DEC-0001"]))

    def test_a_stale_decision_does_not_outweigh_a_current_one(self):
        put(self.root, decision(1, self.doc, "approve", "2026-02-01"))
        put(self.root, decision(2, self.doc, "reject", "2026-05-01", sha="0" * 64))
        self.assertEqual(derive(self.root).state["DOC-0001"], "approved-stated")

    def test_superseded_comes_first_and_a_decision_on_it_counts_for_nothing(self):
        put(self.root, decision(1, self.doc))
        put(self.root, document(2, replaces="DOC-0001"))
        d = derive(self.root)
        self.assertEqual((d.state["DOC-0001"], d.state["DOC-0002"], d.standing["DEC-0001"], d.replaced_by["DOC-0001"]),
                         ("superseded", "draft", "superseded", ["DOC-0002"]))

    def test_replaces_is_of_the_same_kind_only_and_oddities_are_notes(self):
        put(self.root, document(2, replaces="DOC-0002"))
        put(self.root, document(3, replaces="DOC-0009"))
        d = derive(self.root)
        self.assertEqual(d.notes, ["DOC-0002 names itself in replaces", "DOC-0003 replaces DOC-0009, which is not stored"])
        self.assertEqual(d.superseded, set())

    def test_a_decision_on_nothing_is_an_orphan_and_one_on_a_decision_too(self):
        put(self.root, decision(1, {**self.doc, "id": "DOC-0009"}))
        d = derive(self.root)
        self.assertEqual(d.standing["DEC-0001"], "orphan")
        self.assertEqual(d.notes, ["DEC-0001 names DOC-0009, which is not a stored record that can be decided"])

    def test_a_word_that_is_not_approve_or_reject_is_unrecognised(self):
        put(self.root, {**decision(1, self.doc), "decision": "approved"})
        self.assertEqual(derive(self.root).standing["DEC-0001"], "unrecognised")
        self.assertEqual(derive(self.root).state["DOC-0001"], "draft")

    def test_a_hand_added_state_cannot_raise_a_state(self):
        put(self.root, {**document(2), "state": "approved-stated"})
        self.assertEqual(derive(self.root).state["DOC-0002"], "draft")


class Flags(unittest.TestCase):
    def test_nothing_is_flagged_without_an_as_of_date(self):
        root = tmp(self)
        put(root, document(1, review_date="2020-01-01"))
        put(root, authority(1, valid_until="2020-01-01", valid_from="2090-01-01"))
        d = derive(root)
        self.assertEqual([d.flags(r) for r in store.read(root).ordered("document")], [[]])
        self.assertEqual(d.gaps(store.read(root).records["authority"]["AUT-0001"]), [])

    def test_review_due_lapsed_and_not_yet_valid_sit_beside_the_state(self):
        root = tmp(self)
        put(root, document(1, review_date="2026-03-01"))
        put(root, authority(1, valid_until="2026-02-28"))
        put(root, authority(2, valid_from="2026-07-01", decisions=[{"library": "hunt", "gate": "approve", "scope": "x"}]))
        d = derive(root, "2026-06-01")
        recs = d.store.records
        self.assertEqual(d.flags(recs["document"]["DOC-0001"]), ["review-due"])
        self.assertEqual(d.flags(recs["authority"]["AUT-0001"]), ["lapsed"])
        self.assertEqual(d.flags(recs["authority"]["AUT-0002"]), ["not-yet-valid"])
        self.assertEqual(d.state["DOC-0001"], "draft")        # the flag never replaces the state

    def test_the_day_itself_is_not_before(self):
        root = tmp(self)
        put(root, document(1, review_date="2026-06-01"))
        put(root, authority(1, valid_until="2026-06-01", valid_from="2026-06-01"))
        d = derive(root, "2026-06-01")
        self.assertEqual([d.flags(r) for r in d.store.ordered("document")] + [d.flags(r) for r in d.store.ordered("authority")],
                         [[], []])


class Gaps(unittest.TestCase):
    def test_every_gap_of_the_decisions_with_its_exact_wording(self):
        root = tmp(self)
        put(root, document(1))                                                           # no objective
        put(root, document(2))
        put(root, objective(1, parent_document=None, measures=[]))                       # no parent, no measure
        put(root, objective(2, parent_document="DOC-0002"))
        put(root, line(1, objectives=["OBJ-0001", "OBJ-0042"]))                          # a missing objective
        put(root, authority(1, issued_by=None))
        d = derive(root)
        recs = d.store.records
        self.assertEqual(d.gaps(recs["document"]["DOC-0001"]), ["document has no objective"])
        self.assertEqual(d.gaps(recs["objective"]["OBJ-0001"]), ["objective has no parent document", "objective has no measure"])
        self.assertEqual(d.gaps(recs["line"]["LOE-0001"]), ["line names missing objective OBJ-0042"])
        self.assertEqual(d.gaps(recs["authority"]["AUT-0001"]), ["authority names no issuing document"])
        self.assertEqual(d.empty_levels(), ["operational", "tactical"])

    def test_a_superseded_record_has_no_gaps_of_its_own(self):
        root = tmp(self)
        put(root, objective(1, measures=[]))
        put(root, objective(2, replaces="OBJ-0001"))
        d = derive(root)
        self.assertEqual(d.gaps(d.store.records["objective"]["OBJ-0001"]), [])

    def test_two_roles_over_one_scope_conflict_on_both_and_never_resolve(self):
        root = tmp(self)
        put(root, authority(1, role="Role A"))
        put(root, authority(2, role="role  a"))                                          # the same role, read as one line
        put(root, authority(3, role="Role B"))
        d = derive(root)
        self.assertEqual({i: d.conflicts_of(i) for i in ("AUT-0001", "AUT-0002", "AUT-0003")},
                         {"AUT-0001": ["AUT-0003"], "AUT-0002": ["AUT-0003"], "AUT-0003": ["AUT-0001", "AUT-0002"]})
        a = d.store.records["authority"]["AUT-0003"]
        self.assertIn("conflict: AUT-0001 and AUT-0003 cover (library, gate, scope) with different roles", d.gaps(a))
        self.assertEqual(d.state["AUT-0001"], d.state["AUT-0003"])

    def test_a_different_gate_or_scope_or_library_is_no_conflict(self):
        root = tmp(self)
        put(root, authority(1, role="A"))
        put(root, authority(2, role="B", decisions=[{"library": "clear", "gate": "two-person", "scope": "scenario approval"}]))
        put(root, authority(3, role="C", decisions=[{"library": "hunt", "gate": "approve", "scope": "scenario approval"}]))
        put(root, authority(4, role="D", decisions=[{"library": "clear", "gate": "approve", "scope": "other"}]))
        d = derive(root)
        self.assertEqual([d.conflicts_of(r.id) for r in d.store.ordered("authority")], [[]] * len(d.store.ordered("authority")))

    def test_a_replaced_authority_conflicts_with_nothing(self):
        root = tmp(self)
        put(root, authority(1, role="A"))
        put(root, authority(2, role="B", replaces="AUT-0001"))
        d = derive(root)
        self.assertEqual([d.conflicts_of(r.id) for r in d.store.ordered("authority")], [[]] * len(d.store.ordered("authority")))


class Trust(unittest.TestCase):
    def test_nothing_is_above_drafted_and_an_empty_record_is_a_skeleton(self):
        root = tmp(self)
        put(root, document(1))
        put(root, document(2, title="", issuer=""))
        put(root, {**authority(1), "trust_status": "tested", "reviewed": True})
        d = derive(root)
        self.assertEqual([d.trust(r) for r in d.store.ordered("document")], ["drafted", "skeleton"])
        self.assertEqual(d.trust(d.store.records["authority"]["AUT-0001"]), "drafted")


if __name__ == "__main__":
    unittest.main()
