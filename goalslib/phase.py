"""`goals phase`: the phase-document contract (family contract part 17) applied to GOALS.

GOALS is handed documents and hands back ONE Markdown document for a person or an agent to act on: the goals for a period.
It is SECOND in the owner's main loop. Strat2Task turns guidance into a chain (strategy, objectives, effects, tasks); GOALS
takes that chain, the owner's lines of effort and operation and a period, and says what is to be true by when, along which
lines, and who may decide what. PLANS reads this document next.

The items:

    line       a line of effort or operation, from a `goals-line/1` record (or a line a person took from the owner's text). Its
               goals are grouped under it, in order.
    goal       what is to be true by the end of the period. One for each effect a line takes in (a line that names an
               objective takes in its effects). It rests on the effect and its objective(s), sits `under` its line, carries the
               effect's own measure with its own target, carries what the effect and the current tasks under it `concerns` (a key, for PLANS to match
               against the libraries' items), rests on those tasks, and says who decides.
    authority  who may decide what, by role: reference content, from `goals-authority/1` records.

Nothing is invented: a goal's words are "By the end of <period>: " and the effect's own statement; its measure is the effect's;
what it concerns is the effect's and that of its current tasks. What the chain does not hold is a gap, never a goal. What was handed in about the work done
(an outcome's recorded value, an EVAL ledger row) is shown `beside` the goal that carries the measure: it edits no goal. What is a judgement (a lesson that suggests a change, a chain item retired upstream)
is a `proposed` row that waits for a person.

What the contract and the phase spec left open is settled in docs/notes.md ("Phase: points settled while building").
"""

import re

from . import __version__, text as screen
from .spine import REGISTRY, inputs, phasedoc, records
from .spine.text import one_line, norm, TOKEN as PLAIN

TOKEN = "goals"
UPSTREAM, LEARN, EVAL = "s2t", "learn", "eval"
GOAL, LINE, AUTHORITY = "goal", "line", "authority"
LINE_SCHEMA, AUTHORITY_SCHEMA = "goals-line/1", "goals-authority/1"
LEDGER_SCHEMA = "eval-ledger/1"
LINE_ID = re.compile(r"LOE-[0-9]{4,}")
AUTHORITY_ID = re.compile(r"AUT-[0-9]{4,}")
CHAIN_ID = re.compile(r"[OE]-[0-9]{2,}")
TASK_ID = re.compile(r"T-[0-9]{2,}")
GOAL_ID = re.compile(r"GOAL-(LOE-[0-9]{4,})-([OE]-[0-9]{2,})")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
TEXT = 400
PLAIN_CAP = 380
NONE_COVERS = "no authority covers it"
NO_PERIOD = "not given"
STATEMENT_TEMPLATE = "By the end of {period}: {statement}"
NO_PERIOD_TEMPLATE = "By the end of the period (not given): {statement}"
LISTED = 4                       # the IDs a gap that sums up many items names before it says "and N more"
RETIRE_WORD = re.compile(r"\bretire\b", re.I)
ALSO_ABOUT = "Also about this item"
RANK = "Rank"                                  # the beside row of a line whose record states `rank`
SAME_ITEM = "these concern the same item and may not all be wanted"
PERIOD_NAMED = re.compile(r"\bperiod(?::| to| of| is)\s+([^.;\n]{1,60})", re.I)       # a lesson that names a period: `period: 2027 Q1`


def goal_id(line, effect):
    """The ID of a goal: derived from the line and the effect it rests on, so it is the same while both are."""
    return f"GOAL-{line}-{effect}"


def library_of(word):
    found = REGISTRY.find(word) if isinstance(word, str) else None
    return found["token"] if found else None


def clip(value, cap):
    line = one_line(value, 10 ** 6)[0]
    return line if len(line) <= cap else line[:cap - 3] + "..."


def some(ids, shown=LISTED):
    ids = list(ids)
    head = ", ".join(ids[:shown])
    return head + (f" and {len(ids) - shown} more" if len(ids) > shown else "")


def plural(n, one, many=None):
    return f"{n} {one}" if n == 1 else f"{n} {many or one + 's'}"


class Ctx:
    """What one run collects."""

    def __init__(self):
        self.unused, self.gaps, self.assumed, self.read, self.cuts = [], {}, {}, [], set()

    def skip(self, inp, why, fault):
        self.unused.append({"name": inp.rel, "why": why, "fault": fault})

    def gap(self, ident, text, closes, whom, items=None):
        """A gap; `items` (revision 5, E5): the IDs it is about, where several things have the same wording: one gap, not one for each."""
        row = {"id": ident, "text": clip(text, 250), "closes": clip(closes, 130), "for": whom}
        if items:
            row["items"] = list(items)
        self.gaps.setdefault(ident, row)

    def assume(self, ident, text, stands_for):
        self.assumed.setdefault(ident, {"id": ident, "text": clip(text, 300), "stands_for": clip(stands_for, 100)})

    def text(self, value, name, cap=TEXT):
        """One line of an outside text as it may be shown: one line, screened (design 9.3), cut at the cap. A cut is said."""
        line, cut = screen.shown(value, cap)
        if cut:
            line = line[:cap - 3] + "..."
            self.cuts.add(name)
        return line


# ---------------------------------------------------------------- reading what was handed in

def concern_ok(entry):
    """What a `concerns` entry may be (17.3, D12): one token, either `<token>:<id>` (split at the FIRST colon: an ID may hold colons)
    or a subject word of letters, digits and hyphens."""
    return PLAIN.fullmatch(entry) is not None and (phasedoc.CONCERN_WORD.fullmatch(entry) is not None
                                                   or phasedoc.CONCERN_REF.fullmatch(entry) is not None)


def concerns_of(item, doc, ctx):
    """(the entries an item of the chain concerns that are well formed, sorted; how many were not)."""
    said = [ctx.text(c, doc.name, 100) for c in item.get("concerns") if isinstance(c, str)] if isinstance(item.get("concerns"), list) else []
    return sorted({c for c in said if concern_ok(c)}), len({c for c in said if c and not concern_ok(c)})


def measure_of(item):
    """(the measure of an effect as a goal may carry it, whether the effect's measure has no kind): only a `moe` is a measure for a goal;
    a measure whose `kind` is null says neither performance nor effectiveness, so it is no measure for a goal (C6, D12)."""
    measure = item.get("measure")
    if not isinstance(measure, dict):
        return None, False
    return (measure if measure.get("kind") == "moe" else None), measure.get("kind") is None


class Effect:
    """A goal-able item of the chain: an objective or an effect, as the Strat2Task document holds it. Its parents are its `under`,
    what it concerns is its `concerns` (both keys of the item), and a `proposed` or `retired` state is what it is."""

    def __init__(self, item, doc, ctx):
        self.id, self.kind, self.state = item["id"], item["kind"], item.get("state")
        self.statement = ctx.text(item.get("text"), doc.name)
        under = item.get("under") if isinstance(item.get("under"), list) else []
        self.parents = sorted({p for p in under if isinstance(p, str) and CHAIN_ID.fullmatch(p)})
        self.concerns, self.bad_concerns = concerns_of(item, doc, ctx)
        self.measure, self.no_kind = measure_of(item)
        self.tasks = []                  # the tasks under it, set by the chain

    def relied(self):
        """The tasks under this effect that a goal may rely on: those a person has confirmed (`current`). A `proposed` task is not
        relied on; a `retired` one is left out."""
        return sorted((t for t in self.tasks if t.state == "current"), key=lambda t: t.id)

    def goal_concerns(self):
        """What a goal on this effect concerns: the effect's own entries and those of every task relied on, one sorted list."""
        return sorted({*self.concerns, *(c for t in self.relied() for c in t.concerns)})


class Task:
    """A task of the Strat2Task document: only what it concerns, and where it stands, is read here (its role is the Strat2Task
    document's own, for a later module that is handed that document too)."""

    def __init__(self, item, doc, ctx):
        self.id, self.state = item["id"], item.get("state")
        self.concerns, self.bad_concerns = concerns_of(item, doc, ctx)
        under = [item.get("group"), *(item.get("under") if isinstance(item.get("under"), list) else [])]
        self.parents = sorted({p for p in under if isinstance(p, str) and CHAIN_ID.fullmatch(p)})


class Chain:
    """The Strat2Task document used: the newest one handed in."""

    def __init__(self, inp, ctx):
        self.input, self.items, self.tasks = inp, {}, {}
        for item in inp.value.get("items", []):
            if isinstance(item, dict) and isinstance(item.get("id"), str) and item.get("kind") in ("objective", "effect", "task") \
                    and isinstance(item.get("text"), str):
                if item["kind"] == "task" and TASK_ID.fullmatch(item["id"]):
                    self.tasks[item["id"]] = Task(item, inp, ctx)
                elif item["kind"] != "task" and CHAIN_ID.fullmatch(item["id"]):
                    self.items[item["id"]] = Effect(item, inp, ctx)
        for task in self.tasks.values():
            for parent in task.parents:
                if parent in self.items and self.items[parent].kind == "effect":
                    self.items[parent].tasks.append(task)

    def proposed_tasks(self):
        """The IDs of the tasks no person has confirmed: what they concern is not relied on."""
        return sorted(i for i, t in self.tasks.items() if t.state == "proposed")

    def proposed(self):
        """The IDs of the objectives and effects no person has confirmed: nothing rests on them."""
        return sorted(i for i, e in self.items.items() if e.state == "proposed")

    def covered(self, goals_on):
        """The objectives that sit under at least one of the effects or objectives `goals_on` names."""
        out = set()
        for ident in goals_on:
            item = self.items.get(ident)
            if item is not None:
                out.add(ident)
                out |= {p for p in item.parents if p in self.items}
        return out


class Line:
    def __init__(self, inp, rec, ctx):
        self.input, self.id = inp, rec["id"]
        name = ctx.text(rec.get("name"), inp.name)
        end = ctx.text(rec.get("end_state"), inp.name)
        self.name = name or f"line {self.id}"
        self.end = end
        taken = rec.get("takes_in") if isinstance(rec.get("takes_in"), list) else []
        self.takes_in = sorted({t for t in taken if isinstance(t, str) and CHAIN_ID.fullmatch(t)})
        self.bad_takes = len([t for t in taken if not (isinstance(t, str) and CHAIN_ID.fullmatch(t))])
        period = ctx.text(rec.get("period"), inp.name, 200) if isinstance(rec.get("period"), str) else ""
        self.period = period or None
        self.replaces = rec.get("replaces") if isinstance(rec.get("replaces"), str) else None
        rank = rec.get("rank")                                # a whole number of 1 or more; anything else is read as stating none
        self.rank = rank if isinstance(rank, int) and not isinstance(rank, bool) and rank >= 1 else None
        self.bad_rank = "rank" in rec and self.rank is None

    @property
    def text(self):
        return f"{self.name}: {self.end}" if self.end else self.name


class Authority:
    def __init__(self, inp, rec, ctx):
        self.input, self.id = inp, rec["id"]
        self.role = ctx.text(rec.get("role"), inp.name, 100) or f"authority {self.id}"
        self.entries = []
        for e in rec.get("decisions") if isinstance(rec.get("decisions"), list) else []:
            if isinstance(e, dict) and all(isinstance(e.get(k), str) for k in ("library", "gate", "scope")):
                self.entries.append({"library": ctx.text(e["library"], inp.name, 40).casefold(), "gate": ctx.text(e["gate"], inp.name, 40),
                                     "scope": ctx.text(e["scope"], inp.name, 200)})
        self.valid_from = rec.get("valid_from") if isinstance(rec.get("valid_from"), str) and DATE.fullmatch(rec["valid_from"]) else None
        self.valid_until = rec.get("valid_until") if isinstance(rec.get("valid_until"), str) and DATE.fullmatch(rec["valid_until"]) else None
        self.replaces = rec.get("replaces") if isinstance(rec.get("replaces"), str) else None

    def mine(self):
        return [e for e in self.entries if e["library"] == TOKEN]

    def window(self, today):
        """`lapsed`, `not yet valid` or None, judged against `today` (the date of made_at) only; no clock."""
        if today is None:
            return None
        if self.valid_until and self.valid_until < today:
            return "lapsed"
        if self.valid_from and self.valid_from > today:
            return "not yet valid"
        return None

    def covers(self, goal, line, effect, parents):
        """Whether one of the entries about goals names this goal: it says `goal` or `goals`, or names the goal, its line or an
        item of the chain it rests on. Matching words and IDs only: no scope is read as prose."""
        names = {goal.casefold(), line.casefold(), effect.casefold(), *(p.casefold() for p in parents)}
        for e in self.mine():
            words = set(re.findall(r"[a-z0-9-]+", e["scope"].casefold()))
            if words & {"goal", "goals"} or words & names:
                return True
        return False


class Held:
    """What the inputs hold that GOALS uses, sorted so that the order they were handed in changes nothing."""

    def __init__(self, loaded, ctx, made_at, period, snapshots=()):
        self.loaded, self.ctx, self.made_at, self.period = loaded, ctx, made_at, period
        self.today = made_at[:10] if made_at else None
        self.old_input = self.old = None
        self.chain = None
        self.lines, self.authorities = {}, {}
        self.line_proposals = []
        self.decisions, self.lessons, self.issues = [], [], []
        self.lesson_decisions, self.learn_none = [], []      # a person's or a model's decision about a lesson; a LEARN document with nothing for goals
        self.outcomes, self.ledgers = [], []
        self.snaps = {}
        self._folders()
        self._own()
        self._chain()
        self._lines()
        self._authorities()
        self._text_proposals()
        self._learn()
        self._records()
        self._other()
        self._snapshots()

    # -- a record inside a folder is rested on by the folder's hash and its own (`member`, D8)
    def _folders(self):
        self.folder_of = {}
        for top in self.loaded.items:
            if top.kind == "folder":
                for child in top.children:
                    if child.sha256:
                        self.folder_of.setdefault(child.sha256, top.sha256)
        self.top = {i.sha256 for i in self.loaded.items if i.sha256}

    def rest(self, inp, ident):
        """(the input an item rests on, the ID, the member): for a record inside a folder, the folder's hash and the record's hash;
        for any other input its own hash and no member. An input that was also handed in by itself is rested on by itself."""
        folder = self.folder_of.get(inp.sha256)
        if folder is None or inp.sha256 in self.top:
            return (inp.sha256, ident, "")
        return (folder, ident, inp.sha256)

    # -- its own earlier document
    def _own(self):
        docs = self.loaded.documents_of(TOKEN)
        if docs:
            self.old_input, self.old = docs[0]
        for inp, _ in docs[1:]:
            self.ctx.unused.append({"name": inp.name, "why": "an earlier document of this module", "fault": False, "role": "earlier"})

    # -- the Strat2Task document: the newest is the chain
    def _chain(self):
        found = [i for i in self.loaded._all() if i.kind == "document" and library_of(i.value.get("library")) == UPSTREAM]
        found.sort(key=lambda i: (i.value.get("made_at") or "", i.sha256), reverse=True)
        for n, inp in enumerate(found):
            if n == 0:
                self.chain = Chain(inp, self.ctx)
            else:
                self.ctx.skip(inp, "an older Strat2Task document: the newest one is the chain", False)

    # -- lines and authorities: records
    def _records_of(self, schema, pattern, label):
        seen, by_id = set(), {}
        for inp, rec in self.loaded.records(schema):
            if inp.sha256 in seen:
                continue
            seen.add(inp.sha256)
            ident = rec.get("id")
            if not (isinstance(ident, str) and pattern.fullmatch(ident)):
                self.ctx.skip(inp, f"a {label} record with no ID of its shape", True)
                continue
            by_id.setdefault(ident, []).append((inp, rec))
        out = []
        for ident, many in sorted(by_id.items()):
            if len(many) > 1:
                for inp, _ in many:
                    self.ctx.skip(inp, "its ID is also another record's: neither is used", False)
            else:
                out.append(many[0])
        return out

    def _lines(self):
        for inp, rec in self._records_of(LINE_SCHEMA, LINE_ID, "line"):
            self.lines[rec["id"]] = Line(inp, rec, self.ctx)
        replaced = {l.replaces: l for l in self.lines.values() if l.replaces}
        self.replaced = {}
        for old_id, new in sorted(replaced.items()):
            if old_id in self.lines and old_id != new.id:
                gone = self.lines.pop(old_id)
                self.replaced[old_id] = new
                self.ctx.skip(gone.input, f"replaced by the line {new.id}", False)

    def _authorities(self):
        for inp, rec in self._records_of(AUTHORITY_SCHEMA, AUTHORITY_ID, "authority"):
            self.authorities[rec["id"]] = Authority(inp, rec, self.ctx)
        replaced = {a.replaces for a in self.authorities.values() if a.replaces}
        for old_id in sorted(replaced):
            if old_id in self.authorities:
                self.ctx.skip(self.authorities.pop(old_id).input, "replaced by another authority", False)
        for ident, a in sorted(self.authorities.items()):
            if not a.mine():
                self.ctx.skip(a.input, "an authority that decides nothing about goals: it is not shown", False)
                del self.authorities[ident]

    # -- the owner's text: a line becomes an item only through a proposal a person took
    def _text_proposals(self):
        held = {}
        for schema in (records.PROPOSAL, records.DECISION):
            for inp, rec in self.loaded.records(schema):
                if isinstance(rec.get("id"), str):
                    held.setdefault(rec["id"], set()).add(inp.sha256)
        self.twice = {i for i, shas in held.items() if len(shas) > 1}
        for inp, rec in self.loaded.records(records.PROPOSAL):
            found = records.problems(rec)
            if found:
                self.ctx.skip(inp, "the proposal is not whole: " + found[0], True)
            elif rec["id"] in self.twice:
                self.ctx.skip(inp, "its ID is also another record's: neither is used", False)
            elif library_of(rec["becomes"]["library"]) != TOKEN:
                self.ctx.skip(inp, "a proposal for another module", False)
            elif rec["becomes"].get("kind") != LINE:
                self.ctx.skip(inp, "GOALS makes a line from the owner's text, nothing else: no goal and no period is made from a line of text", False)
            else:
                match = inputs.match_proposal(rec, self.loaded)
                if match.state != "found":
                    self.ctx.skip(inp, {"file-not-handed-in": "its file was not handed in: what it made is kept as it was",
                                        "line-gone": "no line of its file says it any more", "unreadable": "its source is unreadable"}[match.state],
                                  False)
                    continue
                bid = rec["becomes"].get("id")
                if bid and not LINE_ID.fullmatch(bid):
                    self.ctx.skip(inp, "its ID is not the ID of a line", False)
                    continue
                row = (inputs.norm(rec["source"]["text"]), rec["becomes"]["text"], inp, rec, match)
                self.line_proposals.append(row)
        self.line_proposals.sort(key=lambda p: p[:2])

    # -- decisions, issues, outcomes
    def _records(self):
        seen = set()
        for inp, rec in self.loaded.records(records.DECISION):
            found = records.problems(rec)
            if found:
                self.ctx.skip(inp, "the decision is not whole: " + found[0], True)
            elif library_of(rec["about"]["library"]) != TOKEN:
                if self.lessons_named(rec["about"]):
                    self.lesson_decisions.append((inp, rec))        # a decision about a lesson addressed to goals (revision 5, E1 (c))
                else:
                    self.ctx.skip(inp, "a decision about another module", False)
            elif rec["id"] in self.twice:
                continue
            else:
                self.decisions.append((inp, rec))
        self.decisions.sort(key=lambda p: (p[1]["made_at"], p[0].sha256))
        self.lesson_decisions.sort(key=lambda p: (p[1]["made_at"], p[0].sha256))
        for inp, rec in self.loaded.records(records.OUTCOME):
            found = records.problems(rec)
            if found:
                self.ctx.skip(inp, "the outcome is not whole: " + found[0], True)
            else:
                self.outcomes.append((inp, rec))
        for inp, rec in self.loaded.records(records.ISSUE):
            if inp.sha256 in seen:
                continue
            seen.add(inp.sha256)
            found = records.problems(rec)
            if found:
                self.ctx.skip(inp, "the issue is not whole: " + found[0], True)
            else:
                self.issues.append((inp, inputs.lesson_id(inp.sha256)))

    # -- a lesson: an item of a handed-in document of another module that is `for` goals, whatever its state there (revision 5, E1)
    def _learn(self):
        found = [i for i in self.loaded._all() if i.kind == "document" and not i.is_view() and library_of(i.value.get("library")) not in (None, TOKEN)]
        for inp in sorted(found, key=lambda i: (i.value.get("made_at") or "", i.sha256)):
            items = [i for i in inp.value.get("items", []) if isinstance(i, dict) and isinstance(i.get("id"), str)]
            predates = not any("for" in i for i in items)         # a document before revision 4: the module is a shown label `For`
            mine = [i for i in items if library_of(shown_of(i).get("For") if predates else i.get("for")) == TOKEN]
            self.lessons += [(inp, i) for i in mine]
            if not mine and library_of(inp.value.get("library")) == LEARN:
                self.learn_none.append(inp)

    def lessons_named(self, about):
        """The lessons a decision's `about` names: (the document's library, the item's ID) of a lesson addressed to goals."""
        return [(inp, item) for inp, item in self.lessons
                if library_of(inp.value.get("library")) == library_of(about["library"]) and item["id"] == about["item"]]

    # -- an EVAL ledger and other records: read, and they edit nothing
    def _other(self):
        for inp, rec in self.loaded.records(LEDGER_SCHEMA):
            self.ledgers.append((inp, rec))
        for schema, why in (("goals-document/1", "a guidance record: the chain already holds what it took from it"),
                            ("goals-objective/1", "a guidance record: the chain already holds what it took from it"),
                            ("goals-decision/1", "a stored decision of GOALS's records: nothing here reads it"),
                            ("goals-context/1", "the retired export toward Strat2Task: nothing here reads it"),
                            ("goals-authorities/1", "a printed list of authorities: the records themselves are read")):
            for inp, _ in self.loaded.records(schema):
                self.ctx.skip(inp, why, False)

    def _snapshots(self):
        for inp in self.loaded._all():
            if inp.kind == "catalogue" and isinstance(inp.value.get("library"), str):
                ids = {i.get("id") for i in inp.value.get("items", []) if isinstance(i, dict) and isinstance(i.get("id"), str)}
                self.snaps.setdefault(inp.value["library"].casefold(), set()).update(ids)


# ---------------------------------------------------------------- the items

def stamp_target(measure):
    """The target of a measure in words, as the measure holds it: never made up."""
    target = measure.get("target")
    if measure.get("target_in_words"):
        return measure["target_in_words"]
    if isinstance(target, bool):
        return "true" if target else "false"
    if isinstance(target, int):
        return str(target)
    if isinstance(target, dict):
        return f"{target.get('op', '').replace('-', ' ')} {target.get('value')}"
    return "no target stated"


def success_text(measure):
    return f"{measure['indicator']}: {stamp_target(measure)}"


def rests_rows(rows):
    """The `rests_on` rows of (input, id, member) triples, sorted; `member` is "" where the input is not a folder."""
    return [{"input": a, "id": b, **({"member": m} if m else {})} for a, b, m in sorted(set(rows), key=lambda p: (p[1], p[0], p[2]))]


def shown_of(item):
    return {r["label"]: r["text"] for r in item.get("shown", []) if isinstance(r, dict) and isinstance(r.get("label"), str)}


def effect_of(goal):
    """The ID of the effect a goal rests on: it is in the goal's own ID."""
    found = GOAL_ID.fullmatch(goal["id"]) if isinstance(goal, dict) else None
    return found.group(2) if found else None


def make_item(ident, kind, text, rests, state="current", group=None, shown=(), measure=None, concerns=None, under=None, carried=True):
    item = phasedoc.new_item(ident, kind, text, state=state, rests_on=rests_rows(rests), group=group, carried=carried,
                             shown=[{"label": l, "text": t} for l, t in shown if t], measure=measure, concerns=concerns, under=under)
    item["sha256"] = phasedoc.item_sha256(item)
    return item


def merged(new_rows, old_item, handed, gone=()):
    """The rows an item rests on: those found now, and those of the earlier item whose input was not handed in again (the same
    row of the same item is allowed: not handed in is not taken back). `gone`: IDs the chain now holds in a state a goal no longer
    rests on (a retired task): their old rows are not carried."""
    rows = {tuple(r) for r in new_rows}
    have = {r[1] for r in rows}
    for row in (old_item or {}).get("rests_on", []):
        if row["input"] not in handed and row["id"] not in have and row["id"] not in gone:
            rows.add((row["input"], row["id"], row.get("member", "")))
    return sorted(rows, key=lambda p: (p[1], p[0], p[2]))


def effective_period(held, own=None):
    return own or held.period_text


def line_item(line, period, rests):
    return make_item(line.id, LINE, line.text, rests, shown=[("Period", period or NO_PERIOD)])


def decides_of(held, goal, line, effect, parents):
    """(the text of Decides, the authorities that make it): the roles of the authorities about goals that cover this goal and are
    not lapsed or not yet valid on the day of made_at."""
    covering = [a for a in held.authorities.values() if a.window(held.today) is None and a.covers(goal, line, effect, parents)]
    if not covering:
        return NONE_COVERS, []
    roles = sorted({a.role for a in covering})
    return "; ".join(roles), sorted(covering, key=lambda a: a.id)


def goal_item(gid, line_id, effect, period, decides, rests, state="current"):
    statement = effect.statement
    text = (STATEMENT_TEMPLATE.format(period=period, statement=statement) if period
            else NO_PERIOD_TEMPLATE.format(statement=statement))
    text, cut = one_line(text, TEXT)
    if cut:
        text = text[:TEXT - 3] + "..."
    rests_on = ", ".join([effect.id, *effect.parents]) + (f"; tasks {', '.join(t.id for t in effect.relied())}" if effect.relied() else "")
    shown = [("Period", period or NO_PERIOD), ("Rests on", rests_on),
             ("Decides", decides),
             ("Success", success_text(effect.measure) if effect.measure else "")]
    return make_item(gid, GOAL, text, rests, state=state, group=line_id, shown=shown, measure=effect.measure,
                     concerns=effect.goal_concerns(), under=[line_id])



# ---------------------------------------------------------------- the document

def old_choice(item, label):
    """What a `shown` row of an earlier item said, with `not given` read as no period."""
    said = shown_of(item).get(label) if item else None
    return None if said in (None, NO_PERIOD) else said


class Run:
    """One build of the data: the items as they were, as they are wanted now, and why each differs."""

    def __init__(self, loaded, case, made_at, period):
        self.loaded, self.case, self.made_at = loaded, case, made_at
        self.ctx = Ctx()
        self.held = Held(loaded, self.ctx, made_at, period)
        self.old = self.held.old
        self.old_items = {i["id"]: dict(i) for i in self.old["items"]} if self.old else {}
        self.final = {i: dict(item) for i, item in self.old_items.items()}
        self.handed = loaded.hashes()
        self.cause = {}
        self.applied, self.same = {}, {}           # item ID -> the lessons whose decision changed it here; item ID -> its `Also about this item` rows
        self.concern, self.why = {}, {}         # (lesson's input, ID) -> the item its row concerns; decision ID -> why the rule said what it said
        self.also = {}                   # item ID -> the further causes of a change that has more than one
        self.proposed = {r["id"]: dict(r) for r in (self.old or {}).get("proposed", [])}
        self.rejected = set()
        self.first = self.old is None
        self.stuck = {}                  # item ID -> the first of its changes nothing handed in could explain
        self.arg_period = self.ctx.text(period, "the period given", 200) if period else None
        self.arg_used = False            # whether the period given (an argument) decided what an item says
        self.chain = self.held.chain
        self.made = set()                # the goals wanted now
        self.line_gaps = {}              # line ID -> what its takes_in names that the chain cannot give a goal for
        self.rested = set()              # the IDs of the owner's lines that something rests on
        self.movable = {}                # goal ID -> how to make it again for another period: its period is its own (no line record or argument gives it)
        self.retire_now = set()          # goals a person is asked to retire (a chain item they rest on is retired upstream)

    # -- causes
    def rec_cause(self, inp, ident):
        return {"kind": "record", "input": inp.sha256, "id": ident, "name": inp.name}

    def up_cause(self, ident):
        return {"kind": "upstream-item", "input": self.chain.input.sha256, "id": ident, "name": self.chain.input.name}

    def upstream_id(self, was, effect):
        """The item of the chain a change of a goal is cited to: the effect, unless the effect itself reads as it did (its words and its
        measure) and only its tasks differ: then the first task relied on now or before whose reliance or whose concerns moved."""
        if was is None or effect.statement not in was["text"] or was.get("measure") != effect.measure:
            return effect.id
        before = {r["id"] for r in was["rests_on"]}
        differ = set(effect.goal_concerns()) ^ set(was.get("concerns", []))
        for t in sorted((t for t in self.chain.tasks.values() if effect.id in t.parents), key=lambda t: t.id):
            if (t.id in before) != (t in effect.relied()) or (differ & set(t.concerns) and differ.isdisjoint(effect.concerns)):
                return t.id
        return effect.id

    def given(self, item, cause):
        if not self.first and cause is not None:
            self.cause.setdefault(item, cause)

    # -- the period of a line: its own record (that record is the cause of a change), else the one given with --period (an argument:
    # it is in `arguments` and is the cause of a change), else the one the item had (nothing handed in says otherwise)
    def period_for(self, line=None, ident=None):
        if line is not None and line.period:
            return line.period, self.rec_cause(line.input, line.id)
        if self.arg_period:
            self.arg_used = True
            return self.arg_period, {"kind": "argument", "name": "period"}
        return old_choice(self.final.get(ident), "Period"), None

    # -- an item as wanted now against the one it was
    def settle(self, ident, make, added, up, steps):
        """`make(**over)` is the item as wanted now, `over` giving the OLD value of a step. A new item is `added`, citing `added`.
        One that differs is `changed`, citing the cause of the first of `up` (what the records and the chain say) and then the
        `steps` ([(name, cause, old value)] in order) whose old value does not give the old item back; one with no cause to cite
        is kept as it was and named in `self.stuck`."""
        was = self.final.get(ident)
        now = make()
        if was is None:
            self.final[ident] = now
            self.given(ident, added)
            return now
        if was["state"] == "retired":
            return was
        if now["sha256"] == was["sha256"]:
            self.final[ident] = {**was, "rests_on": now["rests_on"]}
            return self.final[ident]
        stages = [make(**{k: v for k, _, v in steps})]
        for n in range(len(steps)):
            stages.append(make(**{k: v for k, _, v in steps[n + 1:]}))
        seen = [(stages[0]["sha256"] != was["sha256"], "up", up)] + [
            (stages[n + 1]["sha256"] != stages[n]["sha256"], steps[n][0], steps[n][1]) for n in range(len(steps))]
        causes = []
        for changed, _, cause in seen:
            if changed and cause is not None and cause not in causes:
                causes.append(cause)
        if not causes:
            self.stuck.setdefault(ident, next((name for changed, name, _ in seen if changed), "up"))
            self.final[ident] = {**was, "rests_on": now["rests_on"]}
            return self.final[ident]
        self.final[ident] = now
        self.cause.setdefault(ident, causes[0])
        if causes[1:]:
            self.also.setdefault(ident, causes[1:])
        return now

    def retire(self, ident, cause):
        was = self.final.get(ident)
        if was is None or was["state"] == "retired":
            return
        self.final[ident] = {**was, "state": "retired"}
        self.cause.setdefault(ident, cause)
        self.proposed = {k: r for k, r in self.proposed.items() if r.get("item") != ident and k != ident}

    # -- the work
    def run(self):
        for lid, line in sorted(self.held.lines.items()):
            self.line_of_record(line)
        for lid, line in sorted(self.held.lines.items()):
            self.goals_of(line)
        self.lines_from_text()
        self.old_goals()
        self.old_lines()
        self.authority_items()
        self.lessons()
        self.decide()
        self.proposed = {k: r for k, r in self.proposed.items() if self.alive(r)}
        self.same_item()
        self.place_beside()

    def known(self):
        """{ID: kind} of the items of this document and of the earlier document it carries from (P1)."""
        return {**{i: it["kind"] for i, it in self.old_items.items()}, **{i: it["kind"] for i, it in self.final.items()}}

    def lesson_of(self, cause):
        return next((i for inp, i in self.held.lessons if inp.sha256 == cause.get("input") and i["id"] == cause.get("id")), None) \
            if cause.get("kind") == "lesson" else None

    def items_of(self, row):
        """The existing items a waiting row's lesson concerns (P1): those it names in `concerns` as `<this token>:<ID>`, else the item the row is or
        changes."""
        lesson = self.lesson_of(row["cause"])
        found = phasedoc.lesson_concerns(lesson, TOKEN, self.known()) if lesson else []
        return found or [row["item"] if row["item"] is not None else row["id"]]

    # -- rows that concern the same item (revision 6, P3, P4): named beside each other, made afresh for each document, and ONE gap for a
    # person while any of them waits; nothing is chosen between them
    def same_item(self):
        groups, waiting = {}, set()
        for row in self.proposed.values():
            cause = row.get("cause")
            if isinstance(cause, dict) and cause.get("kind") in ("lesson", "proposal"):
                for item in self.items_of(row):
                    groups.setdefault(item, []).append((row["id"], row["text"]))
                    waiting.add(item)
        for item, causes in self.applied.items():
            for cause in causes:
                held = self.lesson_of(cause)
                said = (held or {}).get("text") if isinstance((held or {}).get("text"), str) else cause["id"]
                groups.setdefault(item, []).append((item, self.ctx.text(said, cause["name"], 280)))
        self.same = {}
        for item, rows in groups.items():
            rows = sorted(set(rows))
            if len(rows) >= 2 and item in self.final:
                self.same[item] = [{"label": ALSO_ABOUT, "id": ident, "text": clip(text, 400) or "-"} for ident, text in rows]
        if any(item in waiting for item in self.same):
            self.ctx.gap("GAP-same-item", SAME_ITEM, "a person decides which of the rows about the same item are wanted; deciding one does not decide the other",
                         "person", sorted({r["id"] for item, rows in self.same.items() if item in waiting for r in rows}))

    # -- what was handed in about a measure a goal carries: beside the goal, outside its hash, never a change
    def place_beside(self):
        goals = [i for i in self.final.values() if i["kind"] == GOAL and i["state"] != "retired" and i.get("measure")]
        wanted = {}
        for g in goals:
            for name in (g["measure"]["id"], g["id"]):
                wanted.setdefault(name, []).append(g)
        new = {}

        def put(goal, label, text, inp, record_id):
            row = {"label": label, "text": clip(text, 400) or "-", "input": inp.sha256}
            if record_id:
                row["id"] = record_id
            if row not in new.setdefault(goal["id"], []):
                new[goal["id"]].append(row)

        for inp, rec in self.held.outcomes:
            placed = False
            for value in rec.get("values", []):
                for g in wanted.get(value["measure"], []):
                    unit = f" {value['unit']}" if value.get("unit") else ""
                    said = str(value["value"]).lower() if isinstance(value["value"], bool) else value["value"]
                    put(g, "Recorded", f"{rec['made_at'][:10]}: {g['measure']['indicator']} = {said}{unit}", inp,
                        rec["id"] if isinstance(rec.get("id"), str) else None)
                    placed = True
            if not placed:
                self.ctx.skip(inp, "an outcome goes to EVAL: it edits no goal", False)
        for inp, rec in self.held.ledgers:
            placed = False
            for row in rec.get("row", []) if isinstance(rec.get("row"), list) else []:
                if isinstance(row, dict) and isinstance(row.get("score"), str) and isinstance(row.get("row"), str):
                    key = row.get("key")
                    for g in wanted.get(row.get("item"), []):
                        put(g, "Scored", row["score"], inp, f"{row['row']}#{key}" if isinstance(key, str) and key else row["row"])
                        placed = True
            if not placed:
                self.ctx.skip(inp, "an EVAL ledger with no row for a measure or a goal here: it edits no goal", False)
        for ident, item in list(self.final.items()):
            line = self.held.lines.get(ident)
            # a line record handed in says its rank now: an earlier `Rank` row is replaced by it, or goes where the record states none
            rows = [dict(r) for r in item.get("beside", []) if r.get("label") != ALSO_ABOUT and not (line is not None and r.get("label") == RANK)]
            if line is not None and line.rank is not None and item["state"] != "retired":
                rows.append({"label": RANK, "text": f"{line.rank}, where 1 is the most important", "input": line.input.sha256, "id": line.id})
            rows += [r for r in new.get(ident, []) if r not in rows]
            rows += self.same.get(ident, [])
            rows.sort(key=lambda r: (r["label"], r["text"], r.get("input", ""), r.get("id", "")))
            item = {k: v for k, v in item.items() if k != "beside"}
            self.final[ident] = {**item, "beside": rows} if rows else item

    def alive(self, row):
        now = self.final.get(row["item"] if row["item"] is not None else row["id"])
        return now is not None and (now["state"] == "proposed" if row["item"] is None else now["state"] != "retired")

    def line_of_record(self, line):
        period, pcause = self.period_for(line, line.id)
        rows = [self.held.rest(line.input, line.id)]

        def make(period=period):
            return line_item(line, period, merged(rows, self.final.get(line.id), self.handed))
        self.settle(line.id, make, self.rec_cause(line.input, line.id), self.rec_cause(line.input, line.id),
                    [("period", pcause, old_choice(self.final.get(line.id), "Period"))])
        if line.bad_rank:
            self.ctx.assume(f"ASM-rank-{line.id}"[:99], f"The rank of line {line.id} is not a whole number of 1 or more and was read as stating none.",
                            "the rank of the line")
        if line.bad_takes:
            self.ctx.assume("ASM-takes-in", f"{plural(line.bad_takes, 'entry')} of takes_in in the line records ha"
                            f"{'s' if line.bad_takes == 1 else 've'} no ID of an objective or an effect and was left out.",
                            "what the line takes in")

    def named_effects(self, line, chain, every=False):
        """(the effects a line takes in, [what it names that the chain gives no goal for]): an objective stands for its effects."""
        effects, trouble = [], []
        for cid in line.takes_in:
            item = chain.items.get(cid)
            if item is None:
                trouble.append(f"{cid}, which the chain does not hold")
            elif item.state != "current" and not every:
                trouble.append(f"{cid}, which is {'retired' if item.state == 'retired' else 'not settled'} in the chain")
            else:
                found = [item] if item.kind == "effect" else [e for e in chain.items.values()
                                                              if e.kind == "effect" and cid in e.parents and (every or e.state == "current")]
                if not found:
                    trouble.append(f"{cid}, which has no effect")
                effects += found
        return sorted({e.id: e for e in effects}.values(), key=lambda e: e.id), trouble

    def goals_of(self, line):
        chain = self.chain
        if chain is None:
            return
        effects, trouble = self.named_effects(line, chain)
        for e in effects:
            if e.state != "current":
                continue
            gid = goal_id(line.id, e.id)
            period, pcause = self.period_for(line, gid)
            was = self.final.get(gid)
            if was is not None and was["state"] == "retired":
                self.ctx.gap("GAP-retired-named", f"A line names an effect of a goal that is retired: {gid}. A retired goal never returns.",
                             "give the line a new ID, or a person decides what the owner meant", "person")
                continue
            decides, covering = decides_of(self.held, gid, line.id, e.id, e.parents)
            ignoring = [a for a in self.held.authorities.values() if a.covers(gid, line.id, e.id, e.parents)]
            dcause = self.rec_cause(sorted(ignoring, key=lambda a: a.id)[0].input, sorted(ignoring, key=lambda a: a.id)[0].id) if ignoring else None
            rows = [self.held.rest(chain.input, e.id), *[self.held.rest(chain.input, p) for p in e.parents if p in chain.items],
                    *[self.held.rest(chain.input, t.id) for t in e.relied()], self.held.rest(line.input, line.id)]
            gone = set(chain.tasks)

            def make(period=period, decides=decides, gid=gid, e=e, rows=rows, gone=gone):
                return goal_item(gid, line.id, e, period, decides, merged(rows, self.final.get(gid), self.handed, gone))
            self.made.add(gid)
            if not line.period and not self.arg_period:
                self.movable[gid] = make
            self.settle(gid, make, self.rec_cause(line.input, line.id), self.up_cause(self.upstream_id(was, e)),
                        [("period", pcause, old_choice(was, "Period")), ("decides", dcause, shown_of(was).get("Decides") if was else None)])
        if trouble:
            self.line_gaps[line.id] = trouble

    def lines_from_text(self):
        held = self.held
        extra = [r[3]["becomes"].get("id") or "" for r in held.line_proposals]
        top = [next_number(self.old_items, held, extra)]

        def next_id():
            ident = f"LOE-{top[0]:04d}"
            top[0] += 1
            return ident
        for _, text, inp, rec, match in held.line_proposals:
            rest = held.rest(match.source, match.id)
            wanted = rec["becomes"].get("id")
            same = [i for i in self.final.values() if i["kind"] == LINE and match.id in [r["id"] for r in i["rests_on"]]]
            ident = wanted or (same[0]["id"] if same else next_id())
            if ident in held.lines or ident in held.replaced:
                self.ctx.skip(inp, "its ID is also a line record's: the record is used", False)
                continue
            before = self.final.get(ident)
            if before is not None and before["state"] == "retired":
                self.ctx.skip(inp, "its line is retired: an item never comes back", False)
                continue
            self.rested.add(match.id)
            taken = records.taken(rec)
            period, pcause = self.period_for(None, ident)
            state = "current" if taken else (before["state"] if before else "proposed")
            said = self.ctx.text(rec["becomes"]["text"], inp.name)
            item = make_item(ident, LINE, said, merged([rest], before, self.handed), state=state, shown=[("Period", period or NO_PERIOD)])
            prop = {"kind": "proposal", "input": inp.sha256, "id": rec["id"], "name": inp.name}
            if before is None:
                self.final[ident] = item
                if taken:
                    self.given(ident, prop)
                else:
                    self.proposed[ident] = {"id": ident, "item": None, "change": "added", "text": said, "cause": prop, "carried": True}
            elif item["sha256"] != before["sha256"] or item["state"] != before["state"]:
                if not taken and before["state"] != "proposed":
                    self.proposed[f"P-{rec['id']}"] = {"id": f"P-{rec['id']}", "item": ident, "change": "changed", "text": said,
                                                       "cause": prop, "carried": True}
                    continue
                same_text = before["text"] == item["text"]
                cause = prop if not same_text or before["state"] == "proposed" else pcause
                if cause is None:
                    self.stuck.setdefault(ident, "up")
                    self.final[ident] = {**before, "rests_on": item["rests_on"]}
                else:
                    self.final[ident] = item
                    self.cause.setdefault(ident, cause)
                    if before["state"] == "proposed" and not taken:
                        self.cause.pop(ident, None)
                        self.proposed[ident] = {"id": ident, "item": None, "change": "added", "text": said, "cause": prop, "carried": True}
            else:
                self.final[ident] = {**before, "rests_on": item["rests_on"]}

    def old_goals(self):
        """An earlier goal that is not made now: kept, retired or proposed for retirement, and why."""
        chain, held = self.chain, self.held
        for gid, was in sorted(self.old_items.items()):
            if was["kind"] != GOAL or was["state"] != "current" or gid in self.made:
                continue
            found = GOAL_ID.fullmatch(gid)
            lid, eid = (found.group(1), found.group(2)) if found else (None, None)
            cause = None
            if lid in held.replaced:
                new = held.replaced[lid]
                self.retire(gid, self.rec_cause(new.input, new.id))
                continue
            line = held.lines.get(lid)
            effect = chain.items.get(eid) if chain else None
            if line is not None and chain is not None:
                every, _ = self.named_effects(line, chain, every=True)
                if eid not in {e.id for e in every}:
                    self.retire(gid, self.rec_cause(line.input, line.id))
                    continue
            if chain is None:
                continue                                       # the chain was not handed in again: kept, and said
            if effect is None:
                self.line_gaps.setdefault(f"goal {gid}", [f"{eid}, which the chain does not hold"])
                continue
            if effect.state == "retired":
                self.ask_retire(gid, eid)
                continue
            if effect.state != "current":
                self.line_gaps.setdefault(f"goal {gid}", [f"{eid}, which is not settled in the chain"])
                continue
            if line is None:                                   # the line record was not handed in again: the goal is as it was
                self.made.add(gid)
                period = old_choice(was, "Period")
                decides = shown_of(was).get("Decides", NONE_COVERS)
                rows = [self.held.rest(chain.input, effect.id), *[self.held.rest(chain.input, p) for p in effect.parents if p in chain.items],
                        *[self.held.rest(chain.input, t.id) for t in effect.relied()]]
                gone = set(chain.tasks)

                def make(gid=gid, was=was, effect=effect, rows=rows, period=period, decides=decides, lid=lid, gone=gone):
                    return goal_item(gid, lid, effect, period, decides, merged(rows, was, self.handed, gone))
                self.movable[gid] = make
                self.settle(gid, make, None, self.up_cause(self.upstream_id(was, effect)), [])

    def ask_retire(self, gid, eid):
        row = f"P-RET-{gid}"
        if row in self.rejected or self.final[gid]["state"] == "retired":
            return
        self.retire_now.add(gid)
        self.proposed[row] = {"id": row, "item": gid, "change": "retired",
                              "text": f"Retire {gid}: the chain retired {eid}, which it rests on.", "cause": self.up_cause(eid)}

    def old_lines(self):
        for lid, was in sorted(self.old_items.items()):
            if was["kind"] != LINE or was["state"] != "current" or lid in self.held.lines:
                continue
            if lid in self.held.replaced:
                new = self.held.replaced[lid]
                self.retire(lid, self.rec_cause(new.input, new.id))
                continue
            rests = was.get("rests_on", [])
            if rests and all(r["id"].startswith("ln-") for r in rests):
                verdict = self.loaded.recheck(self.old, was)
                if verdict == "gone":
                    names = {r["sha256"]: r["name"] for r in self.old["built_from"]}
                    now = next((i for i in self.loaded.texts() if i.name == names.get(rests[0]["input"])), None)
                    if now is not None:
                        self.retire(lid, {"kind": "owner-line", "input": now.sha256, "id": rests[0]["id"], "name": now.name})

    def authority_items(self):
        for aid, a in sorted(self.held.authorities.items()):
            window = a.window(self.held.today)
            said = "; ".join(f"{e['gate']} {e['scope']}" for e in a.mine())
            text = f"{a.role} may decide: {said}"
            valid = f"{a.valid_from or 'any time'} to {a.valid_until or 'no end'}" + (f", {window}" if window else "")
            rows = [self.held.rest(a.input, aid)]

            def make(a=a, text=text, valid=valid, rows=rows):
                return make_item(aid, AUTHORITY, self.ctx.text(text, a.input.name), merged(rows, self.final.get(aid), self.handed),
                                 shown=[("Valid", valid)])
            self.settle(aid, make, self.rec_cause(a.input, aid), self.rec_cause(a.input, aid), [])
        for aid, was in sorted(self.old_items.items()):
            if was["kind"] == AUTHORITY and was["state"] == "current" and aid not in self.held.authorities:
                newer = next((a for a in self.held.authorities.values() if a.replaces == aid), None)
                if newer is not None:
                    self.retire(aid, self.rec_cause(newer.input, newer.id))

    # -- a lesson addressed to goals (revision 5, E1): read whatever its state, its own proposed row, nothing applied by itself
    def lessons(self):
        held = self.held
        for inp, lesson in held.issues:
            self.ctx.read.append({"kind": "lesson", "input": inp.sha256, "id": lesson, "effect": "nothing-to-change"})
        for inp in held.learn_none:
            self.ctx.read.append({"kind": "lesson", "input": inp.sha256, "id": inp.name, "effect": "none-for-this-module"})
        before = {(r["input"], r["id"]): r["effect"] for r in (self.old or {}).get("read", []) if r.get("kind") == "lesson"}
        said = set()
        for inp, item in held.lessons:
            if phasedoc.asks_of(item) == "attention":
                self.attention(inp, item, said)
            else:
                self.one_lesson(inp, item, before, said)
        if any("asks" not in item for _, item in held.lessons if phasedoc.asks_of(item) == "attention"):
            self.ctx.assume("ASM-asks", "An item addressed to this module that does not say what it asks is read as asking for attention.", phasedoc.NO_ASKS)

    def attention(self, inp, item, said):
        """An item for goals that asks only for attention (5.2 H1): read once, with the effect `noted`, the sending library and its text; no
        proposed row and no change. A decision about it changes nothing."""
        lid = item["id"]
        self.ctx.read.append({"kind": "lesson", "input": inp.sha256, "id": lid, "effect": "noted",
                              "from": library_of(inp.value.get("library")), "text": item.get("text")})
        for dinp, rec in sorted(((i, r) for i, r in self.held.lesson_decisions
                                 if library_of(r["about"]["library"]) == library_of(inp.value.get("library")) and r["about"]["item"] == lid),
                                key=lambda p: (p[1]["made_at"], p[0].sha256)):
            if (dinp.sha256, rec["id"]) in said:
                continue
            mark = {"kind": "decision", "input": dinp.sha256, "id": rec["id"]}
            ok, under, _ = self.count(rec, self.concerned(inp, item), item)
            if not ok:
                self.not_counted(dinp, mark)
            elif rec["about"]["item_sha256"] != item.get("sha256"):
                self.ctx.read.append({**mark, "effect": "stale", **under})
            else:
                self.ctx.read.append({**mark, "effect": "nothing-to-change", **under})
            said.add((dinp.sha256, rec["id"]))

    def lesson_rows(self, lid):
        """The proposed rows that a lesson caused: those of the earlier document and those made now."""
        return [r for r in self.proposed.values() if isinstance(r.get("cause"), dict) and r["cause"].get("kind") == "lesson" and r["cause"].get("id") == lid]

    def one_lesson(self, inp, item, before, said):
        lid = item["id"]
        cause = {"kind": "lesson", "input": inp.sha256, "id": lid, "name": inp.name}
        text = item.get("text") if isinstance(item.get("text"), str) and item["text"].strip() else f"Look at {lid}."
        effect = "proposed"
        if item.get("state") == "retired":
            effect = "nothing-to-change"                           # withdrawn: nothing is proposed from it; a row already waiting stays
        elif before.get((inp.sha256, lid)) == "rejected":
            effect = "rejected"                                    # a person rejected it, and its hash is the same: not proposed again
        else:
            self.propose_lesson(inp, lid, cause, text)
        here = [(i, r) for i, r in self.held.lesson_decisions
                if library_of(r["about"]["library"]) == library_of(inp.value.get("library")) and r["about"]["item"] == lid]
        for dinp, rec in sorted(here, key=lambda p: (p[1]["made_at"], p[0].sha256)):
            mark = {"kind": "decision", "input": dinp.sha256, "id": rec["id"]}
            ok, under, via = self.count(rec, self.concerned(inp, item), item)
            if not ok:
                if (dinp.sha256, rec["id"]) not in said:
                    self.not_counted(dinp, mark)
                    said.add((dinp.sha256, rec["id"]))
                continue
            if rec["about"]["item_sha256"] != item.get("sha256"):
                if (dinp.sha256, rec["id"]) not in said:
                    self.ctx.read.append({**mark, "effect": "stale", **under})
                    said.add((dinp.sha256, rec["id"]))
                continue
            rows = self.lesson_rows(lid)
            done = False
            if rec["decision"] == "reject":
                for row in rows:
                    done = self.drop_row(row, {**mark, "name": dinp.name}, cause, via) or done
                effect = "rejected"
            else:
                for row in rows:
                    if self.apply_row(row, {**mark, "name": dinp.name}, cause, text, via):
                        done = True
                    else:
                        row["text"] = self.ctx.text(f"{phasedoc.ACCEPTED_NOT_APPLIED}. The lesson: {self.ctx.text(text, inp.name, 280)}", inp.name)
                effect = "applied" if done else "nothing-to-change"
            if (dinp.sha256, rec["id"]) not in said:
                self.ctx.read.append({**mark, "effect": "applied" if done else "nothing-to-change", **under})
                said.add((dinp.sha256, rec["id"]))
        if effect == "proposed" and not self.lesson_rows(lid):
            effect = "nothing-to-change"                           # nothing to change: the goal it names is retired or already as it says
        self.ctx.read.append({"kind": "lesson", "input": inp.sha256, "id": lid, "effect": effect})

    def propose_lesson(self, inp, lid, cause, text):
        """The proposed row of a lesson: a change to each goal it names (a retirement where it says to retire, a move of the period where it
        names one), else a new item to take or leave (a line, the one thing GOALS holds that no record is needed for)."""
        goals = {i["id"]: i for i in self.final.values() if i["kind"] == GOAL}
        named = {g for g in re.findall(r"GOAL-LOE-[0-9]{4,}-[OE]-[0-9]{2,}", text) if g in goals}
        for cid in re.findall(r"[OE]-[0-9]{2,}", text):
            named |= {g for g, i in goals.items() if effect_of(i) == cid}
        said = self.ctx.text(text, inp.name, 380)
        retire, moved = bool(RETIRE_WORD.search(text)), PERIOD_NAMED.search(text)
        if named:
            for gid in sorted(named):
                goal = goals[gid]
                if goal["state"] == "retired" or (not retire and moved and old_choice(goal, "Period") == self.period_named(moved)):
                    continue                                       # nothing to change: a retired goal never returns; the period is as it says
                row = f"P-{gid}-{lid}"[:99]
                self.proposed[row] = {"id": row, "item": gid, "change": "retired" if retire else "changed", "text": said, "cause": cause, "carried": True}
            return
        old = next((r for r in self.lesson_rows(lid) if r["item"] is None and r["id"] in self.final), None)
        ident = old["id"] if old else f"LOE-{next_number(self.old_items, self.held, list(self.final)):04d}"
        before = self.final.get(ident)
        if before is not None and before["state"] != "proposed":
            return
        self.final[ident] = make_item(ident, LINE, said, [], state="proposed")
        self.proposed[ident] = {"id": ident, "item": None, "change": "added", "text": said, "cause": cause, "carried": True}

    def period_named(self, found):
        return self.ctx.text(found.group(1).strip(), "the period a lesson names", 60)

    def concerned(self, inp, lesson):
        """The IDs of the EXISTING items the row a lesson causes concerns (P1): the items its `concerns` names as `<this token>:<ID>`, else the item
        of the row it became. Asked again, it answers as the first time, after the row is gone."""
        key = (inp.sha256, lesson["id"])
        if key not in self.concern:
            known = self.known()
            found = phasedoc.lesson_concerns(lesson, TOKEN, known)
            if not found:
                found = [i for i in (next((r["item"] or r["id"] for r in self.lesson_rows(lesson["id"])), None),) if i in known]
            self.concern[key] = found
        return self.concern[key]

    def count(self, rec, items, lesson=None):
        """(whether the decision counts, the `under` of its `read` row, the cause that names the list and the entry): the one rule of the
        spine, `records.counts`, asked with the kinds of the items the row concerns and the lesson's `Change` word; never decided here."""
        known = self.known()
        items = items if isinstance(items, list) else [items] if items is not None else []
        shown = lesson.get("shown") if isinstance(lesson, dict) else None
        change = next((r.get("text") for r in shown or [] if isinstance(r, dict) and r.get("label") == "Change"), None)
        kinds = [known[i] for i in items if i in known]
        ok, why, entry = records.counts(rec, {"library": TOKEN, "kinds": kinds, "change": change}, self.held.loaded)
        self.why[rec["id"]] = why
        if not ok or entry is None:
            return ok, {}, None
        under = rec["under"]
        return ok, {"under": {"entry": entry["id"], "level": under["level"]}}, {"kind": "record", "input": under["actions_sha256"], "id": entry["id"]}

    def not_counted(self, inp, mark):
        """A decision that counts for nothing: listed under `unused` with the rule's reason, and read so."""
        self.ctx.skip(inp, "counts for nothing: " + self.why[mark["id"]], False)
        self.ctx.read.append({**mark, "effect": "counts-for-nothing"})

    def decided(self, mark, cause, item, via=None):
        """The cause of a change that a decision about a lesson made: the decision, and the lesson as a further cause; a decision that counts
        under an entry of a list of authorized actions (`via`) names the list and the entry beside it."""
        self.applied.setdefault(item, []).append(cause)
        if item in self.cause:
            further = self.also.setdefault(item, [])
            further += [c for c in (mark, cause, via) if c is not None and c != self.cause[item] and c not in further]
        else:
            self.cause[item] = mark
            self.also[item] = [c for c in (cause, via) if c is not None]

    def apply_row(self, row, mark, cause, text, via=None):
        """What GOALS knows how to apply of an accepted lesson: retire a goal; move a goal's period where the lesson names one and the period is
        not the line's own or the argument's. True where something changed."""
        item = self.final.get(row["item"]) if row["item"] is not None else None
        if item is None or item["state"] == "retired":
            return False
        if row["change"] == "retired":
            self.final[row["item"]] = {**item, "state": "retired"}
            self.proposed = {k: r for k, r in self.proposed.items() if r.get("item") != row["item"] and k != row["item"]}
            self.decided(mark, cause, row["item"], via)
            return True
        moved = PERIOD_NAMED.search(text)
        make = self.movable.get(row["item"])
        if moved and make is not None:
            new = make(period=self.period_named(moved))
            if new["sha256"] != item["sha256"]:
                self.final[row["item"]] = new
                self.proposed.pop(row["id"], None)
                self.decided(mark, cause, row["item"], via)
                return True
        return False

    def drop_row(self, row, mark, cause, via=None):
        """A person's reject of a lesson: the row goes; an item it proposed is retired where an earlier document held it, else never made."""
        self.proposed.pop(row["id"], None)
        if row["item"] is None:
            if row["id"] in self.old_items:
                self.final[row["id"]] = {**self.final[row["id"]], "state": "retired"}
                self.decided(mark, cause, row["id"], via)
            else:
                self.final.pop(row["id"], None)
        return True

    def decide(self):
        held = self.held
        for inp, rec in held.decisions:
            mark = {"kind": "decision", "input": inp.sha256, "id": rec["id"]}
            about = rec["about"]
            now = self.final.get(about["item"])
            ok, under, via = self.count(rec, about["item"] if now is not None else None)
            if not ok:
                self.not_counted(inp, mark)
                continue
            row = self.proposed.get(about.get("proposal"))
            fits = now is not None and (about["item_sha256"] == now["sha256"] or (row is not None and row["item"] is None and row["id"] == about["item"]))
            if not fits or (now["state"] == "retired" and rec["decision"] == "accept"):
                self.ctx.read.append({**mark, "effect": "stale", **under})
                continue
            before = now["state"]
            if rec["decision"] == "accept":
                if row is not None and row["item"] == about["item"] and row["change"] == "retired":
                    self.final[about["item"]] = {**now, "state": "retired"}
                elif before == "proposed":
                    self.final[about["item"]] = {**now, "state": "current"}
            elif row is not None and row["item"] is not None:
                pass                                              # a rejected change: the row goes, the item stays
            elif before != "retired":
                self.final[about["item"]] = {**now, "state": "retired"}
            after = self.final[about["item"]]["state"]
            if row is not None:
                self.proposed.pop(row["id"], None)
                if rec["decision"] == "reject":
                    self.rejected.add(row["id"])
            elif after == "retired":
                self.proposed = {k: r for k, r in self.proposed.items() if r.get("item") != about["item"] and k != about["item"]}
            if after != before:
                self.cause[about["item"]] = {**mark, "name": inp.name}
                if via is not None:
                    self.also[about["item"]] = [*self.also.get(about["item"], []), via]
            self.ctx.read.append({**mark, "effect": "applied" if after != before or (row is not None and rec["decision"] == "reject")
                                  else "nothing-to-change", **under})


def next_number(old_items, held, extra):
    top = 0
    for ident in [*old_items, *held.lines, *held.replaced, *extra]:
        if isinstance(ident, str) and LINE_ID.fullmatch(ident):
            top = max(top, int(ident[4:]))
    return top + 1


def ids_of(items, kind=None, state=None):
    return sorted(i["id"] for i in items if (kind is None or i["kind"] == kind) and (state is None or i["state"] == state))


def gaps_of(run):
    """The gaps: what could not be settled, each with what would close it."""
    ctx, held, chain, final = run.ctx, run.held, run.chain, run.final
    live = [i for i in final.values() if i["state"] != "retired"]
    goals = [i for i in live if i["kind"] == GOAL and i["state"] == "current"]
    lines = [i for i in live if i["kind"] == LINE and i["state"] == "current"]
    if not run.loaded.usable():
        ctx.gap("GAP-input", "Nothing usable was handed in.", "hand in the Strat2Task document and the lines of effort", "hub")
    elif chain is None:
        ctx.gap("GAP-no-chain", "No Strat2Task document was handed in, so no goal can be made or checked against the chain.",
                "hand in the phase document Strat2Task made", UPSTREAM)
    if chain is not None and not lines:
        ctx.gap("GAP-no-lines", "No line of effort or of operation was handed in, so no goal sits on a line.",
                "hand in goals-line/1 records that name what each line takes in (takes_in), or take a proposal for each line of your text",
                "person")
    if chain is not None:
        covered = chain.covered({effect_of(i) for i in goals})
        bare = [ident for ident, e in sorted(chain.items.items()) if e.kind == "objective" and e.state == "current" and ident not in covered]
        if len(bare) == 1:
            ctx.gap(f"GAP-under-no-goal-{bare[0]}", f"objective {bare[0]} of the chain is under no goal.",
                    f"name {bare[0]}, or one of its effects, in the takes_in of a line", "person")
        elif bare:
            ctx.gap("GAP-under-no-goal", "Objectives of the chain are under no goal.",
                    "name each, or one of its effects, in the takes_in of a line", "person", bare)
    for lid, trouble in sorted(run.line_gaps.items()):
        if lid.startswith("goal "):
            ctx.gap(f"GAP-rests-{lid[5:]}"[:99], f"{lid} rests on {trouble[0]}.", "hand in the Strat2Task document that holds it, or a person decides", "person")
        else:
            ctx.gap(f"GAP-line-names-{lid}", f"line {lid} names {'; '.join(trouble)}.",
                    "correct the takes_in of the line, or have Strat2Task settle the item", "person")
    gone = {i["id"] for i in lines if chain is not None and not any(g.get("group") == i["id"] for g in live if g["kind"] == GOAL)
            and not any(g.get("group") == i["id"] for g in final.values() if g["kind"] == GOAL)}
    bare = [lid for lid in sorted(gone) if lid not in run.line_gaps]
    if len(bare) == 1:
        ctx.gap(f"GAP-line-{bare[0]}", f"line {bare[0]} has no goal: it names nothing in the chain.",
                "name the objectives or effects of the chain it takes in (takes_in), in a line record", "person")
    elif bare:
        ctx.gap("GAP-line-no-goal", "Lines have no goal: they name nothing in the chain.",
                "name the objectives or effects of the chain each takes in (takes_in), in a line record", "person", bare)
    if goals and not any(i["kind"] == AUTHORITY for i in live):
        ctx.gap("GAP-no-authority", "No authority about goals was handed in, so no goal says who decides.",
                "hand in goals-authority/1 records with an entry for the library goals", "person")
    elif goals:
        none = [g["id"] for g in goals if shown_of(g).get("Decides") == NONE_COVERS]
        if none:
            ctx.gap("GAP-no-cover", f"{plural(len(none), 'goal')} no authority covers: {some(none)}.",
                    "give an authority an entry for goals that names the goal, its line or its chain item", "person")
    def unkinded(goal):
        effect = chain.items.get(effect_of(goal)) if chain is not None else None
        return goal.get("measure") is None and effect is not None and effect.no_kind
    nokind = [g["id"] for g in goals if unkinded(g)]
    if nokind:
        ctx.gap("GAP-measure-kind", f"{plural(len(nokind), 'goal')} rest on an effect whose measure does not say whether it measures performance or "
                f"effectiveness, so it is no measure for a goal: {some(nokind)}.",
                "state the kind of the measure in Strat2Task: `moe` for an effect", UPSTREAM)
    nomeasure = [g["id"] for g in goals if g.get("measure") is None and g["id"] not in nokind]
    if nomeasure:
        ctx.gap("GAP-no-measure", f"{plural(len(nomeasure), 'goal')} rest on an effect with no measure of effectiveness, so nothing can "
                f"show they were reached: {some(nomeasure)}.", "state a measure of effectiveness for the effect, in Strat2Task", UPSTREAM)
    notarget = [g["id"] for g in goals if g.get("measure") and g["measure"]["target"] is None and not g["measure"]["target_in_words"]]
    if notarget:
        ctx.gap("GAP-no-target", f"{plural(len(notarget), 'goal')} carry a measure with no target: {some(notarget)}.",
                "state a target for the measure, in Strat2Task", UPSTREAM)
    if held.snaps:
        bad = []
        for g in goals:
            for entry in g.get("concerns", []):
                lib, sep, ident = entry.partition(":")
                snap = held.snaps.get(lib.casefold()) if sep else None
                if snap is not None and ident not in snap:
                    bad.append(f"{g['id']} ({entry})")
        if bad:
            ctx.gap("GAP-concerns", f"{plural(len(bad), 'entry')} of what goals concern is in no handed-in catalogue: {some(bad)}.",
                    "correct the entry in Strat2Task, or hand in the current catalogue", "person")
    if run.stuck:
        rest = sorted(run.stuck)
        if rest:
            ctx.gap("GAP-kept", f"{plural(len(rest), 'item')} could not be changed here, as nothing handed in holds a record to cite: {some(rest)}.",
                    "hand in the record that says what changed", "hub")
    if run.old is not None:
        rechecked = []
        for i in final.values():
            if i["id"] in run.old_items and i["state"] == "current" and i["rests_on"] \
                    and not any(r["input"] in run.handed for r in i["rests_on"]):
                rechecked.append(i["id"])
        rechecked.sort()
        if rechecked:
            ctx.gap("GAP-recheck", f"{plural(len(rechecked), 'item')} rest on an input that was not handed in again, so they could not be "
                    f"re-checked: {some(rechecked)}.", "hand in the line and authority records, or the owner's text, again", "hub")
    for text in run.loaded.texts():
        loose = [n for n, line in text.lines() if inputs.line_id(line) not in run.rested and not any(
            inputs.line_id(line) in {r["id"] for r in i["rests_on"]} for i in final.values())]
        if loose:
            ctx.gap(f"GAP-lines-{text.name}"[:99], f"{plural(len(loose), 'line')} of {text.name} {'was' if len(loose) == 1 else 'were'} not turned "
                    "into a line or a period.", "write a proposal for each line that is to become a line of effort or a period", "person")


def assumptions_of(run):
    ctx, held, final = run.ctx, run.held, run.final
    goals = [i for i in final.values() if i["kind"] == GOAL and i["state"] != "retired"]
    lines = [i for i in final.values() if i["kind"] == LINE and i["state"] != "retired"]
    if lines and not any(old_choice(i, "Period") for i in lines):
        ctx.assume("ASM-period", "no period was given: the goals are stated for the period, undated.", "the period the goals are for")
    chain = held.chain
    bad = (sum(e.bad_concerns for e in chain.items.values()) + sum(t.bad_concerns for t in chain.tasks.values() if t.state == "current")) \
        if chain is not None else 0
    if bad:
        ctx.assume("ASM-concerns-dropped", f"{plural(bad, 'entry', 'entries')} of what the chain items and tasks concern ha{'s' if bad == 1 else 've'} not "
                   "one token (<token>:<id>, or a word of letters, digits and hyphens) and was left out of the goals.", "what those items concern")
    tasks = chain.proposed_tasks() if chain is not None else []
    if tasks:
        ctx.assume("ASM-task-proposed", f"{plural(len(tasks), 'task')} of the Strat2Task document {'is' if len(tasks) == 1 else 'are'} proposed, which no "
                   f"person has confirmed, so what {'it' if len(tasks) == 1 else 'they'} concern{'s' if len(tasks) == 1 else ''} is not relied on "
                   f"in the goals: {some(tasks)}.", "a person's confirmation of each task in Strat2Task")
    waiting = held.chain.proposed() if held.chain is not None else []
    if waiting:
        ctx.assume("ASM-upstream-proposed", f"{plural(len(waiting), 'item')} of the Strat2Task document {'is' if len(waiting) == 1 else 'are'} proposed, "
                   f"which no person has confirmed, so no goal rests on {'it' if len(waiting) == 1 else 'them'}: {some(waiting)}.",
                   "a person's confirmation of each item in Strat2Task")
    if goals:
        ctx.assume("ASM-goal-words", "A goal is the effect's own statement set under the period, with the effect's own measure and target: "
                   "nothing is added.", "what each goal is to reach, and how it would be shown")
    if lines:
        ctx.assume("ASM-line-kind", "A line record is a line of effort or of operation alike: the record does not say which.",
                   "whether a line is of effort or of operation")
    if any(i["kind"] == AUTHORITY for i in final.values()):
        ctx.assume("ASM-authority", "An authority record handed in is taken as in force unless its dates, against the day of made_at, say "
                   "otherwise; its approval is not read here.", "whether each authority was approved")


def build(loaded, case, made_at, period=None):
    """The data of the document (not yet sealed by `phasedoc.prepare`)."""
    run = Run(loaded, case, made_at, period)
    run.run()
    ctx, held, final = run.ctx, run.held, run.final
    old = run.old
    gaps_of(run)
    assumptions_of(run)
    for name in sorted(ctx.cuts):
        ctx.unused.append({"name": name, "why": "a text of it was cut at 400 characters", "fault": True})
    held_ids = loaded.ids_by_hash()
    items = order(final)
    data = {
        "library": TOKEN, "version": __version__, "case": case, "made_at": made_at, "built_from": loaded.built_from(),
        "revised_from": {"name": held.old_input.name, "sha256": old["sha256"]} if old else None,
        "items": items, "assumptions": sorted(ctx.assumed.values(), key=lambda a: a["id"]),
        "gaps": sorted(ctx.gaps.values(), key=lambda g: g["id"]), "changes": [],
        "proposed": sorted(run.proposed.values(), key=lambda r: r["id"]), "asked": [], "answers": [],
        "read": sorted(ctx.read, key=lambda r: (r["kind"], r["id"], r["input"])),
        "unused": sorted(({**r} for r in ctx.unused + loaded.unused()), key=lambda r: (r["name"], r["why"], r.get("role", ""))),
        "suggested_timing": [{"text": "Run this again when the next Strat2Task document or the lines of the next period are handed in.",
                              "label": "suggestion"}],
    }
    if run.arg_used:
        data["arguments"] = {"period": run.arg_period}
    if old is not None:
        rows = []
        for row in phasedoc.diff(old, {"items": items}):
            rows.append(change_row(run, row))
        data["changes"] = [r for r in rows if r]
        missing = [r for r, c in zip(phasedoc.diff(old, {"items": items}), rows) if c is None]
        if missing:                                   # a difference nothing handed in explains: keep the item as it was
            for r in missing:
                was = run.old_items.get(r["item"])
                final[r["item"]] = was if was else final[r["item"]]
                if was is None:
                    final.pop(r["item"], None)
            data["items"] = order(final)
            return build_again(data, run, missing)
    data["headline"] = headline(data)
    return data


def change_row(run, row):
    """A change with its cause (and the further causes, where it had more than one), or None where nothing handed in explains it."""
    cause = run.cause.get(row["item"])
    if not cause:
        return None
    also = run.also.get(row["item"])
    return {**row, "cause": cause, **({"also": also} if also else {})}


def build_again(data, run, missing):
    """The items that nothing explained were put back as they were: said, and the changes made again."""
    ids = [r["item"] for r in missing]
    run.ctx.gap("GAP-kept-unexplained", f"{plural(len(ids), 'item')} differ from the earlier document in a way nothing handed in explains, so "
                f"{'it was' if len(ids) == 1 else 'they were'} kept as it was: {some(ids)}.", "hand in the record that says what changed", "hub")
    old = run.old
    data["changes"] = [r for r in (change_row(run, row) for row in phasedoc.diff(old, {"items": data["items"]})) if r]
    data["gaps"] = sorted(run.ctx.gaps.values(), key=lambda g: g["id"])
    data["headline"] = headline(data)
    return data


def order(final):
    """The items as they are written: each line with its goals under it, in order; then the authorities."""
    out = []
    lines = sorted((i for i in final.values() if i["kind"] == LINE), key=lambda i: i["id"])
    for line in lines:
        out.append(line)
        out += sorted((i for i in final.values() if i["kind"] == GOAL and i.get("group") == line["id"]), key=lambda i: i["id"])
    seen = {i["id"] for i in out}
    out += sorted((i for i in final.values() if i["id"] not in seen and i["kind"] == GOAL), key=lambda i: i["id"])
    out += sorted((i for i in final.values() if i["kind"] == AUTHORITY), key=lambda i: i["id"])
    return out


def headline(data):
    items = data["items"]
    goals = [i for i in items if i["kind"] == GOAL and i["state"] == "current"]
    lines = [i for i in items if i["kind"] == LINE and i["state"] == "current"]
    if not data["built_from"] and not data["unused"]:
        return "Nothing was handed in: it says what it needs."
    waits = len([g for g in data["gaps"] if g["for"] == "person"]) + len(data["proposed"])
    if not goals:
        return f"No goal could be made: {waits} {'waits' if waits == 1 else 'wait'} for a person, and the gaps say what is needed."
    return (f"{plural(len(goals), 'goal')} on {plural(len(lines), 'line')} for the period; "
            f"{waits} {'waits' if waits == 1 else 'wait'} for a person.")
