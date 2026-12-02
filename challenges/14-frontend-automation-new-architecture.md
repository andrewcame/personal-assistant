---
id: CH-14
tag: Frontend automation
type: challenge
status: open
horizon: now
updated: 2026-12-02
pillars: [P4, P5, P8, P9]
focus: [automation]
jd: [JD-05, JD-06, JD-07, JD-09]
jira: []
outcome:
goals: []
links: [CH-13, IMP-03, IMP-06, IMP-21]
people: []
---

# Challenge 14 — Frontend Automation For The New Architecture

## Context

- AC's current understanding is that the Pico landing page may remain in `pico.frontend`, while Join and Sign In move to Exerp white label. The frontend would use Exerp APIs rather than the Pico backend; the retained scope and ownership remain to be confirmed.
- Existing frontend automation may need its test data from Exerp APIs rather than Supergraph. This is the intended end-state challenge, not an interim Pico backend strategy.
- The previous December migration target is now estimated at February 2027, potentially later; [CH-13](13-2027-business-direction-transition.md) tracks the transition.

## Challenge

How do we adapt `pico.frontend` automation to the new architecture, retaining useful coverage and obtaining the data it needs?

## Questions To Explore

- Which current tests cover retained journeys, and which should stay, change or retire?
- What data and Exerp API access does each retained test need?
- Who will own and run the resulting automation?
- Could experimental AI-assisted checks cover brochure content's look and feel, routing and responsiveness as content changes?
- From [IMP-06 Coverage baseline](../improvements/06-qa-knowledge-and-coverage-baseline.md), assess existing Playwright frontend agent quality and whether accessibility checks can be automated. Separately, consider whether page slowness from [IMP-03 Load testing](../improvements/03-front-end-load-and-performance-testing.md) is relevant; responsive layout is not a performance test and the wider load programme remains parked.

## Initial Position

Explore the repository and inventory the tests first. Use the findings and confirmed architecture to decide the end-state coverage and data approach before updating the tests. In a call reported on 2026-11-26, AC and GL discussed experimenting with AI-driven brochure checks; evaluate the idea rather than assuming it is proven or implemented.

## Roadmap

| ID      | Step                                                               | Owner | Depends on | Status | Ticket | Card                                                 |
| ------- | ------------------------------------------------------------------ | ----- | ---------- | ------ | ------ | ---------------------------------------------------- |
| CH-14.1 | Explore pico.frontend tests relevant to the new architecture       | AC    | —          | doing  | —      | Explore pico.frontend tests for the new architecture |
| CH-14.2 | Decide which tests stay, change or retire and how they obtain data | AC    | CH-14.1    | later  | —      | —                                                    |
| CH-14.3 | Update and verify retained tests for the confirmed architecture    | AC    | CH-14.2    | later  | —      | —                                                    |

## Status & Next Action

**Status:** Open — exploring the pico.frontend tests has started (CH-14.1 doing); architecture and future ownership remain provisional.

**Next action:** Finish exploring the `pico.frontend` repository and list the existing tests in scope (CH-14.1).

## Outcome

_Set on closure: achievement, evidence, both or none._
