# GOALS: Guidance, Objectives, Authorities, Lines, Strategy — outline

Date: 2026-12-07. An outline for the owner to review, not a design.

## 1. Purpose

GOALS is the content library for strategy and guidance in the family. It holds the documents and records that say what
an organisation wants, who may decide, and along which lines work is grouped. It is the source that Strat2Task's chain
engine reads to build and confirm its links, and the reference that CLEAR, HARDEN and ASSESS draw approver roles and
authority rules from. Like every library in the family it **takes no action**: no network contact, no credentials, no
change to any system.

The five words, as jobs:

- **Guidance**: the policy and procedural documents that set direction (a data-handling policy, an escalation procedure).
- **Objectives**: the named results an organisation commits to, each with a measurable target.
- **Authorities**: who may decide or approve what, at which level, with what quorum.
- **Lines**: lines of effort that group objectives and tasks under a coherent theme.
- **Strategy**: the top-level statement, in the organisation's own words, that everything else traces to.

GOALS sits at the **top of the family lifecycle**: HUNT finds, CLEAR removes, HARDEN closes, ASSESS checks, and GOALS
says what all of that is for and who signs off. Strat2Task is the chain engine that links and confirms; GOALS is the
content that fills the chain.

## 2. What it owns (and what it does not own)

GOALS owns the **content** of strategy and guidance: the documents, the authority records, the objective definitions,
the line-of-effort groupings and the strategy statements themselves.

It does **not** own:

- the chain engine, link confirmation, tracing or tasking (Strat2Task);
- hunt plans or technique content (HUNT);
- incident response plans or containment steps (CLEAR);
- hardening measures or telemetry requirements (HARDEN);
- audit checks or evidence evaluation (ASSESS);
- data-source pivots or query routing (PATH);
- investigation hosting, ledger custody or GUI (CASE).

## 3. The objects

### 3.1 The item: a guidance document or authority record, pulled by ID

One item per **document or authority entry**, identified by a stable ID. The ID scheme is `<prefix>-<n>` where prefix
is one of `DOC` (guidance document), `OBJ` (objective), `AUT` (authority), `LOE` (line of effort), `STR` (strategy).
IDs are unique within one catalogue.

Sections (each `goals get DOC-001 --section S [--platform P]`):

| section | content |
|---|---|
| `summary` | one paragraph, what this document or record states |
| `text` | the full content, vendor-neutral, no command lines |
| `scope` | what it applies to (platforms, teams, systems) |
| `references` | ids of other GOALS items or external references |
| `authority` | for AUT items: who, may decide what, quorum, escalation path |
| `targets` | for OBJ items: measurable targets, deadlines, owner role |
| `links` | for LOE items: which objectives and tasks fall under this line |
| `sources` | where the content came from (document hash, person, date) |

Catalogue item: `kind` is one of `guidance`, `objective`, `authority`, `line-of-effort`, `strategy`.
`action_effect` is `read-only` for all GOALS items (they are content, not actions).
`status` is computed per item: `skeleton`, `drafted`, `reviewed`, `tested`.

### 3.2 Record format: `goals-item/1`

Each item is a JSON document with schema `goals-item/1`. Reserved keys per the contract: `schema`, `library` (`goals`),
`version`, `sha256`. Own keys: `id`, `kind`, `title`, `sections`, `status`, `authority_level` (optional, for AUT items),
`effective_date`, `review_date`.

### 3.3 Trust status

Status per item, computed from hash-named records: `skeleton` (placeholder, no content), `drafted` (written, unchecked),
`reviewed` (a person not the author passed this hash), `tested` (applied and verified in practice). A model may only
draft; a model's review never makes `reviewed`.

## 4. Inputs and outputs

| From | What | Record | To |
|---|---|---|---|
| Person (owner) | strategy statements, policy documents, authority decisions | TOML or JSON via `goals intake` | stored as items |
| Strat2Task | `snapshot goals` request for current catalogue | `library-catalogue/1` | Strat2Task reads it |
| CLEAR | approver roles needed for gates | `goals get AUT-xxx` | CLEAR references the authority |
| HARDEN | approver roles for hardening gates | `goals get AUT-xxx` | HARDEN references the authority |
| ASSESS | authority to sign off audit results | `goals get AUT-xxx` | ASSESS references the authority |
| HUNT | objectives that justify a hunt | `goals get OBJ-xxx` | HUNT tags its plan |

**Gaps nobody produces**: no library currently writes a `goals-outcome/1` after execution; the feedback loop from
executor to GOALS is a stated gap.

**With nothing supplied**: GOALS works standalone. Without Strat2Task it serves items by ID and lists them. Without
CLEAR/HARDEN/ASSESS it still holds content and authority records. Missing input degrades with gap notes and questions.

**The one private overlay**: `--context DIR` or `FAMILY_PRIVATE_DIR`, subfolder `goals/`. Holds environment-specific
bindings: which authority applies in which environment, local approver names, effective dates per deployment.

**Migration from the owner's earlier material**: the owner's earlier repository holds strategy records (mission, intent,
end-state, ranked priorities, assumptions, constraints), objectives typed by level with parent links, measures typed as
performance or effectiveness with targets and confidence, doctrine hierarchies, and authority-like content in decision
records and review policies. A person would convert these by hand or by a one-off importer: strategy text becomes `STR`
items, objectives become `OBJ` items with targets carried from the measure schema, authority decisions become `AUT`
items, and doctrine groupings become `LOE` items. What is deliberately left behind: environment-specific service names,
operator TODO items, repository settings, build-order specifics, and any example text tied to the old environment. The
old record formats inform the new schema design but no old field is copied verbatim; the new library adds what the old
material lacked (standalone authority records, guidance documents as first-class items, lines of effort as records,
review cadence, and links from lessons back to objectives).

## 5. Boundaries with neighbouring repositories

**Strat2Task**: GOALS holds the content; Strat2Task holds the chain engine (links, confirmation, tracing, tasking).
GOALS writes items; Strat2Task reads them to build its chain. The boundary is content vs. engine. Decision: GOALS does
not suggest links; it is content, not engine.

**CLEAR**: CLEAR needs approver roles for its gates. GOALS provides them as AUT items. CLEAR does not own authority
definitions. Overlap: CLEAR's `handover` may reference GOALS items; GOALS does not know about incidents.

**HARDEN**: same as CLEAR. HARDEN needs approver roles for hardening gates. GOALS provides them.

**ASSESS**: ASSESS needs authority to sign off results. GOALS provides it. ASSESS does not own authority definitions.

**HUNT**: HUNT may tag plans with objectives from GOALS. GOALS does not know about hunts.

**LEARN** (Lessons, Evidence, Analysis, Root Causes, Next Steps): LEARN receives lessons from any phase, groups them by
root cause, and emits proposals (content changes for HUNT, CLEAR, HARDEN, ASSESS; objective changes for Strat2Task) that
a person accepts. It consumes `improvement/1` records. GOALS may reference lessons that affect objectives or authorities
but does not host them.

**ASQ** (Analytical Structured Questions): ASQ holds the question register: PIRs, CCIRs, FFIRs and RFIs. A question has
a kind, who asks, who may answer, why it matters, priority, due date and an answer with provenance; answers flow back as
context to the libraries. It is not an assessment or scoring library. GOALS may reference ASQ items from its `references`
section but does not own requirement records.

**LOADOUT** (Loops, Operating instructions, Actions, Domain knowledge, Objectives, Utilities, Tools): LOADOUT holds the
agents' equipment: workflows as data (loops), SOPs and runbooks that point at HUNT/CLEAR/HARDEN/ASSESS items by ID, the
catalogue of actions an agent may take with effect labels and gates, roles, personas and skills, domain knowledge,
utilities, tools. CASE ingests and runs them; LOADOUT only holds them. GOALS does not overlap with LOADOUT.

GOALS is not a workbench (CASE), not a pivot library (PATH), and not a governance workflow tool.

## 6. Trust and review model

Status is computed, never typed in a data file. Each status change is recorded against a hash. A person-only gate
applies: agents and models never confirm, approve or review. A model may draft content (labelled `suggested`), but a
model's review never makes an item `reviewed`. Hostile text from packs, models, web and hand-overs is treated as
single printable lines with a danger screen. No command lines or product names in public content.

## 7. Risks

1. **Authority drift**: an authority record says one thing, practice does another. Mitigation: review dates, computed status.
2. **Content staleness**: strategy changes but GOALS items are not updated. Mitigation: `review_date` field, gap notes.
3. **Model-drafted policy**: wrong or unsafe policy text. Mitigation: `drafted` is a lead, never advice; person gate.
4. **Overlap with Strat2Task**: confusion about who owns what. Mitigation: clear boundary (content vs. engine), stated here.
5. **Licence**: referenced documents may have terms. Mitigation: reference ids only until checked.
6. **Scope creep into governance tools**: GOALS says what and why; a GRC tool does the workflow. Mitigation: plans only.
7. **Single point of truth**: if GOALS is wrong, every library that references it is wrong. Mitigation: review records, hash-named confirmations.

## 8. Staged build plan

**Stage A (first slice)**: the library by ID with the shared contract. `goals get`, `goals list`, `goals catalogue --json`,
`goals describe --json`, MCP server (`goals_describe`, `goals_get`, `goals_list`, `goals_find`). Contract test copied
from HUNT. Skeleton items for a few invented authorities and objectives. Shippable when `goals get AUT-001 --json`
returns a valid `library-answer/1`.

**Stage B (first useful slice)**: `goals intake` to bring documents in, `goals check` to validate, authority records
that CLEAR and HARDEN can reference. Binding with environment-specific approvers. Shippable when a CLEAR scenario
resolves its approver roles from GOALS.

**Stage C (later)**: `goals-outcome/1` for the feedback loop, integration with Strat2Task's `snapshot goals`,
review workflow with dates, coverage reports. Deferred: automatic staleness detection, multi-tenant authority sets.

## 9. Owner decisions needed

1. **Token**: `goals` (recommended: short, clear, matches the name).
2. **Item key**: free-form IDs like `DOC-001` (recommended: simple, extensible) or structured like `AUT-<org>-<role>`.
3. **Does GOALS suggest links** to Strat2Task, or only Strat2Task suggests? Decision: GOALS does not suggest; it is content, not engine.
4. **Authority record format**: TOML a person fills (recommended: matches `improvement/1` pattern) or JSON code writes.
5. **Review cadence**: fixed dates per item (recommended: `review_date` field, gap note when past) or event-driven.
6. **Package and command names**: `goals` for both (recommended: one word, one command).
7. **Licences**: which external documents may be referenced by id only vs. quoted. Decision: ids only until checked.
