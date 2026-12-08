"""Computed state, flags, trust and gaps (design 5, 6): derived on every read from the records present, never read from a file.

A hand-edited record cannot raise a state: only the stored records of the five kinds, and the hash of a record, decide it.
`derive` has no clock, no environment and writes nothing; the `--as-of` date is the only date it knows. Two authorities that
cover one (library, gate, scope) with different roles are reported and never resolved.
"""

from . import text
from .model import CONFLICTS_SHOWN, DECISION_WORDS, GAP, KIND_ORDER, LEVELS, RECORD_KINDS


class Derived:
    def __init__(self, store, as_of=None):
        self.store, self.as_of = store, as_of
        self.notes = []
        self.superseded = set()
        self.replaced_by = {}     # superseded record ID -> [the IDs that replace it]
        self.standing = {}        # decision ID -> its standing (model.STANDINGS)
        self.winner = {}          # record ID -> the decision that counts
        self.state = {}           # record ID -> its state
        self._decisions = {}      # record ID -> [decision IDs that name it]
        self._groups = []         # [{authority ID: folded role}] for each (library, gate, scope) two or more roles cover
        self._in_groups = {}      # authority ID -> [indexes of the groups it is in]
        self._conflicts = {}
        self._with_objective = set()

    def conflicts_of(self, ident):
        """The IDs of the authorities that cover one (library, gate, scope) with this one under a different role, in number
        order. Reported, never resolved."""
        if ident not in self._conflicts:
            found = set()
            for number in self._in_groups.get(ident, []):
                group = self._groups[number]
                found.update(other for other, role in group.items() if role != group[ident])
            self._conflicts[ident] = sorted(found, key=lambda i: int(i.rsplit("-", 1)[1]))
        return self._conflicts[ident]

    def stale_decisions(self, ident):
        return [d for d in self._decisions.get(ident, []) if self.standing[d] == "stale"]

    def decisions_of(self, ident):
        return list(self._decisions.get(ident, []))

    def trust(self, record):
        """The trust word of a record (design 5.2): only what the records say. Nothing is above `drafted` here: `reviewed`
        and `tested` wait for an authenticated record from the host, which a file cannot be. A record that holds none of
        its content is a `skeleton`."""
        f = record.fields
        if record.kind == "document":
            empty = not (f["title"] or f["issuer"] or f["body_file"])
        elif record.kind == "objective":
            empty = not (f["statement"] or f["measures"] or f["parent_document"] or f["parent_objective"])
        elif record.kind == "line":
            empty = not (f["name"] or f["objectives"] or f["end_state"])
        elif record.kind == "authority":
            empty = not (f["role"] or f["decisions"])
        else:
            empty = False
        return "skeleton" if empty else "drafted"

    def flags(self, record):
        """The flags beside the state (design 5.1): only against an --as-of date, never without one."""
        f, out = record.fields, []
        if self.as_of is None:
            return out
        if record.kind == "document" and f["review_date"] and f["review_date"] < self.as_of:
            out.append("review-due")
        if record.kind == "authority":
            if f["valid_until"] and f["valid_until"] < self.as_of:
                out.append("lapsed")
            if f["valid_from"] and f["valid_from"] > self.as_of:
                out.append("not-yet-valid")
        return out

    def gaps(self, record):
        """The gaps of a record that the records present show, each in the design's exact wording (design 6); none for a
        superseded record."""
        if record.id in self.superseded:
            return []
        f, store, out = record.fields, self.store, []

        def dangling(what, kind, ident):
            if ident is not None and ident not in store.records[kind]:
                out.append(GAP["dangling"].format(what=what, kind=kind, x=ident))

        if record.kind == "document":
            if record.id not in self._with_objective:
                out.append(GAP["no_objective"])
        elif record.kind == "objective":
            if f["parent_document"] is None:
                out.append(GAP["no_parent_document"])
            dangling("objective", "document", f["parent_document"])
            dangling("objective", "objective", f["parent_objective"])
            if not f["measures"]:
                out.append(GAP["no_measure"])
        elif record.kind == "line":
            for ident in f["objectives"]:
                if ident not in store.records["objective"]:
                    out.append(GAP["line_missing"].format(x=ident))
        elif record.kind == "authority":
            if f["issued_by"] is None:
                out.append(GAP["no_issuer_document"])
            dangling("authority", "document", f["issued_by"])
            for other in self.conflicts_of(record.id)[:CONFLICTS_SHOWN]:
                a, b = sorted((record.id, other))
                out.append(GAP["conflict"].format(a=a, b=b))
        if self.as_of is not None:
            flags = self.flags(record)
            if "lapsed" in flags:
                out.append(GAP["lapsed"].format(a=record.id, d=f["valid_until"], e=self.as_of))
            if "not-yet-valid" in flags:
                out.append(GAP["not_yet"].format(a=record.id, d=f["valid_from"], e=self.as_of))
            if "review-due" in flags:
                out.append(GAP["review_due"].format(a=record.id, d=f["review_date"], e=self.as_of))
        return out

    def empty_levels(self):
        """The known levels no live document or objective holds."""
        held = {text.fold(r.fields["level"]) for kind in ("document", "objective") for r in self.store.ordered(kind)
                if r.id not in self.superseded}
        return [level for level in LEVELS if level not in held]


def _scope(entry):
    return (text.fold(entry["library"]), entry["gate"], text.fold(entry["scope"]))


def derive(store, as_of=None):
    d = Derived(store, as_of)
    for kind in RECORD_KINDS:
        records = store.records[kind]
        for record in store.ordered(kind):
            replaced = record.fields["replaces"]
            if replaced is None:
                continue
            if replaced == record.id:
                d.notes.append(f"{record.id} names itself in replaces")
            elif replaced not in records:
                d.notes.append(f"{record.id} replaces {replaced}, which is not stored")
            else:
                d.superseded.add(replaced)
                d.replaced_by.setdefault(replaced, []).append(record.id)
    valid = {}
    for decision in store.ordered("decision"):
        named = decision.fields["target"]
        target = store.find(named) if named else None
        if target is None or target.kind == "decision":
            d.standing[decision.id] = "orphan"
            shown = named if text.TOKEN.fullmatch(named) and len(named) < 30 else "a record"
            d.notes.append(f"{decision.id} names {shown}, which is not a stored record that can be decided")
            continue
        d._decisions.setdefault(named, []).append(decision.id)
        if named in d.superseded:
            d.standing[decision.id] = "superseded"
        elif decision.fields["decision"] not in DECISION_WORDS:
            d.standing[decision.id] = "unrecognised"
        elif decision.fields["target_sha256"] != target.sha256:
            d.standing[decision.id] = "stale"
        else:
            d.standing[decision.id] = "outweighed"
            valid.setdefault(named, []).append(decision)
    for named, decisions in valid.items():
        # the later date wins; equal dates, the higher number (a date that is not one is the lowest of all)
        best = max(decisions, key=lambda x: (x.fields["date"], x.number))
        d.winner[named] = best
        d.standing[best.id] = "counts"
    for kind in RECORD_KINDS:
        for record in store.ordered(kind):
            best = d.winner.get(record.id)
            if record.id in d.superseded:
                d.state[record.id] = "superseded"
            elif best is None:
                d.state[record.id] = "draft"
            else:
                d.state[record.id] = "approved-stated" if best.fields["decision"] == "approve" else "rejected-stated"
    d._with_objective = {r.fields["parent_document"] for r in store.ordered("objective") if r.id not in d.superseded}
    # authorities that cover one (library, gate, scope) with different roles: reported, never resolved
    covers = {}
    for record in store.ordered("authority"):
        if record.id in d.superseded:
            continue
        for entry in record.fields["decisions"]:
            covers.setdefault(_scope(entry), {}).setdefault(record.id, text.fold(record.fields["role"]))
    for holders in covers.values():
        if len(set(holders.values())) > 1:
            d._groups.append(holders)
            for ident in holders:
                d._in_groups.setdefault(ident, []).append(len(d._groups) - 1)
    return d
