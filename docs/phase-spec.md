# Phase spec: what `phase` does in this module

Date: 2026-12-08. It applies part 17 of the family contract (the phase-document contract, held in the HUB repository as
`docs/contract-17.md`) to this module. Schema first: the "complete input" row is the automated case; anything less is an
honest best effort that states its assumptions and gaps. The module prepares; a person or an agent acts and decides.

## GOALS (`goals phase`)

**Job.** From the strategy-to-task chain, state the goals for a period: what is to be true by when, along which
lines of effort, and who may decide what.

| | |
|---|---|
| Complete input | a Strat2Task document; the owner's lines of effort and lines of operation and the period, in GOALS's record schema |
| Also takes | its own earlier document; LEARN's document; an EVAL ledger; authority records |
| Draws on | the chain it was handed; its authority records (reference content) |
| Items | `goal` (rests on objectives and effects of the chain), `line` (a line of effort or operation, grouping goals in order), `authority` (who may decide what, by role) |
| Same across cycles | a goal is the same while it rests on the same objective and line; its period may move without making it a new goal |
| Recommends | which objectives of the chain belong under which line, where the owner's lines name them |
| Assumes | where the owner gave lines of effort and no period: no period, stated |
| Gaps it states | an objective of the chain under no goal; a goal resting on nothing in the chain; a line with no goal; a goal no authority covers; a goal whose objective has no measure, so nothing can show it was reached |
| Asks | no sibling |

**What changes from today.** The direction is reversed: GOALS reads Strat2Task's output. Its `export --for
strat2task` is dropped in favour of `phase`. Its record commands stay.

## Decided

- GOALS comes AFTER Strat2Task in the main loop. It reads Strat2Task's phase document. `export --for strat2task` is retired:
  `phase` replaces it. The record commands (add, template, approve, reject, list, get, gaps, check, authorities) stay.
- Authorities stay in GOALS: who may decide what, by role. They are reference content, kept over time.
- What Strat2Task's document holds (read it, do not guess): items of kind `strategy`, `objective`, `effect`, `task` with the
  record's own ID (`S-01`, `O-01`, `E-01`, `T-01`); effects grouped under their objective and tasks under their effect
  (`group` the nearest parent, `under` every parent); a `measure` on each effect (a measure of effectiveness) and task (a measure of
  performance); what each concerns (`<library>:<id>` or a word); legend items to skip.
- A goal says what is to be true by the end of a period. It rests on one or more objectives or effects of the chain, sits on
  a line of effort or operation, and carries the measure that would show it was reached: the measure of effectiveness of the
  effect it rests on. A goal carries forward what its chain items concern, so a later plan can match it to library items.

## How the build reads this spec (2026-12-08)

- **The wording of a goal is a fixed template**: `By the end of {period}: {statement}`, with `{statement}` the effect's own text as the
  Strat2Task document holds it; with no period, `By the end of the period (not given): {statement}`. Nothing else is added.
- **The ID of a goal** is `GOAL-` and the ID of its line and the ID of its effect: `GOAL-LOE-0001-E-01`. It is the same goal while it rests
  on the same effect and sits on the same line. Its period, wording, measure and concerns move without making a new goal.
- **A line that names an objective names its effects**: one goal for each current effect of the objective; the goal rests on the effect and
  its objective(s). An objective is under a goal when a goal rests on it or on one of its effects.
- **Lines and a period in GOALS's record schema**: a `goals-line/1` record, with the optional keys `rank` (a whole number of 1 or more, 1 the most important; laid beside the line's item as a `Rank` row), `takes_in` (IDs of objectives and effects
  of the chain) and `period` (the owner's words); `--period` gives the period for a line that has none of its own. See `docs/notes.md`.
