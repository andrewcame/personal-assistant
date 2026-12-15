---
id: IMP-14
tag: CI/CD gate
type: improvement
status: not-started
horizon: later
updated: 2026-12-14
pillars: [P4, P6]
focus: [automation]
jd: [JD-08]
goals: []
links: [CH-10, IMP-11]
people: [AE]
---

# Improvement 14 — CI/CD Quality Gate Model

## Context

- Source: [60-day plan](../context/my-role/60-day-plan.md) and job-spec responsibility JD-08 (quality in CI/CD: runs, coverage signals, quality gates). Opened 2026-11-04 from the plan-only row in [horizons.md](../context/my-role/horizons.md). This was the opening assumption; AC confirmed on 2026-12-14 that it remains relevant next year but is not a priority, with no current action.
- Question to answer: what automated signals are visible to engineers throughout the pipeline, not just at the end?

## Objective

- The CI/CD quality gate model defined: the agreed standard, and the gaps between current state and target.

## Related

- Role pillar(s): [P4 Automation Trust & Reliability](../context/role-pillars.md), [P6 Delivery Confidence & Flow](../context/role-pillars.md)
- Originating recommendation: 60-day plan

## Actions & Progress

### 2026-11-16 (legacy review)

- AC marked this a carry-forward candidate for the new role (bigger test improvements). Horizon Later; no cards until the new remit is known.

### 2026-12-14

- AC says this can happen next year and remains relevant, but is not a priority. No current action is set.

### 2026-11-04

- Opened from the plan-only row in horizons.md.

### 2026-11-04 (Platform Technical Lead discovery)

Source: [2026-11-04 Platform Technical Lead](../context/discovery-calls/2026-11-04-platform-technical-lead-staging-reporting.md).

- AE and AC agreed staging should carry more value as a gate: the business does not want issues in prod, so staging has to catch them.
- AE's idea: a staging soak. After a developer merges, the change deploys to staging and is held there for a set time (for example an hour) while a large set of tests runs and monitoring watches; then it is promoted to prod. Mechanisms to hold a change from going further already exist.
- Constraint: balance against what the business and developers need; do not slow delivery. Backend coverage in staging (IMP-11 Backend tests) is the first priority, because it makes the soak worth having.
- The proposed staging soak would depend on backend test coverage; no delivery task is currently confirmed.

## Roadmap

| ID | Step | Owner | Depends on | Status | Card |
| --- | ---- | ----- | ---------- | ------ | ---- |

## Status & Next Action

**Status:** Not started — relevant next year, but not a priority.

**Next action:** None.

## Outcome

- Completed:
- Result: [achievement, team evidence, both or none — set `outcome:` in the front-matter when closed]
