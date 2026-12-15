# Horizons — Now / Next / Later

_Replaces the time-boxed 30/60/90 day plan as the live plan from 2026-10-14. The original [30](30-day-plan.md), [60](60-day-plan.md) and [90](90-day-plan.md) day plans are kept as the onboarding record and as evidence for reviews; this file is what agents should treat as the current plan._

## Driving Theme

_Set 2026-09-30 from the leadership call on microsite sunset ([Leadership Direction](../leadership-direction.md)). If a new leadership signal could change this, Capture flags it as a possible theme change and AC decides; on change, update this section, `context/role-brief.md`, and add a Recent Decision in `state/now.md`._

**Protect peak and migrate safely while preparing for the next direction (AC, 2026-11-25).** Support January peak and microsite sunset, retain and adapt useful automation, complete objectives and reviews, and build agentic-workflow capability. The UK/CH migration is estimated for February 2027, possibly later; retained frontend scope and future ownership remain to be confirmed in [CH-13](../../challenges/13-2027-business-direction-transition.md).

_Previous themes:_ **Leave it in a good place** (2026-11-10 to 2026-11-25); **Get off the microsites** (2026-09-30 to 2026-11-10).

_2026-11-25 (AC):_ the November 16 triage is revised: selected work is revived for peak and the retained frontend, while backend-focused improvements remain parked.

The four focus areas from the original plan still apply as the lens across every horizon:

| Focus Area       | What It Means                                            |
| ---------------- | -------------------------------------------------------- |
| **People**       | Team engagement, knowledge sharing, technical leadership |
| **Ownership**    | Shift left, dev and QA alignment, cross-team quality     |
| **Automation**   | Reliability, confidence, coverage                        |
| **Productivity** | Better visibility, better tooling, reduce repetition     |

## How To Use This File

- Each item is an **outcome**, not a date. Move items between horizons as priorities change; mark them **Done** with a link to the achievement rather than deleting them.
- **Now** — actively being worked; should be small enough to name in a weekly update (limit 8, which `check.py` warns on).
- **Next** — agreed as worthwhile, starts when a Now item frees up capacity.
- **Later** — direction of travel; revisit quarterly.
- **Legacy** — kept but not planned (from 2026-11-16): no cards or roadmap duty; revive deliberately.
- Every item is carried by a challenge or improvement, which holds the detail. This file holds the plan, not the working notes.
- A plan item or job-spec gap with no record is a **candidate source**, not a commitment: confirm with AC that it is relevant and active before opening a record or task. `check.py validate` errors on any row with no record.

## Now (short term)

_2026-12-14: outcomes with explicitly confirmed current work; records with no current action say so._

| Outcome                                | Focus        | Carried by                                                                             | Status                                                                                                  |
| -------------------------------------- | ------------ | -------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| 2026 objectives and EOY reviews        | People       | [Improvement 08](../../improvements/08-2026-objectives-calibration-and-eoy-reviews.md) | In progress — TMW's EOY is done; remaining team and AC reviews due by 2027-01-15                        |
| Current business transition            | Ownership    | [Challenge 13](../../challenges/13-2027-business-direction-transition.md)              | Open — carry on as is; team adjustment is linked to IMP-22; no other next action confirmed              |
| Portal E2E scope                        | Automation   | [Improvement 20](../../improvements/20-portal-e2e-automation.md)                     | Current task: create an initiative to scope Portal E2E and assign it to TMW; not yet created            |
| Frontend automation exploration        | Automation   | [Challenge 14](../../challenges/14-frontend-automation-new-architecture.md)                                                 | Open — investigate pico.frontend tests for the new architecture (CH-14.1; existing card)               |
| Retained automation coverage baseline  | Automation   | [Improvement 06](../../improvements/06-qa-knowledge-and-coverage-baseline.md)          | Open — coverage map done (IMP-06.7); no current action; may be superseded after Pico/Exerp decision     |
| Simplified app mobile coverage         | Automation   | [Challenge 09](../../challenges/09-population-scale-mobile-app-testing.md)             | Open — confirmed Android coverage work (CH-09.13 and CH-09.14; existing card)                           |
| Exerp migration QA outreach            | Ownership    | [Improvement 21](../../improvements/21-exerp-migration-qa-support.md)                  | Reach out to LC during 2026; scope remains uncertain; no specific date                                  |

## Next (mid term)

| Outcome                       | Focus      | Carried by                                                               | Status                                                                                  |
| ----------------------------- | ---------- | ------------------------------------------------------------------------ | --------------------------------------------------------------------------------------- |
| Agentic QA personal training  | Automation | [Improvement 19](../../improvements/19-qa-in-agentic-business-workflows.md) | Live task, likely next year — repo review, intro Foundry course, possible QA strategy and notes links |

## Later (long term)

_Carry-forward candidates for the new role: bigger test improvements AC may bring forward once the 2027 remit is known._

| Outcome                                                  | Focus        | Carried by                                                                                    | Status                                                                                                                                       |
| -------------------------------------------------------- | ------------ | --------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| Shared assistant harness consolidation                  | Productivity | [Improvement 05](../../improvements/05-assistant-skill-backlog.md)                            | Later — first-stage review and cleanup complete; later team-data extraction, shared-harness docs/skills, and dashboard work not started       |
| QA flow metrics baseline in Jira                         | Productivity | [Improvement 04](../../improvements/04-jira-qa-flow-metrics-baseline.md)                      | Later, lower priority — one confirmed task: update Claude/Copilot to have a metrics dashboard                                                |
| QA engagement in paired, AI-assisted initiative delivery | Ownership    | [Challenge 11](../../challenges/11-qa-engagement-in-ai-paired-initiative-delivery.md)         | Later — one confirmed task: review next steps                                                                                                |
| Front-end load and performance testing                   | Automation   | [Improvement 03](../../improvements/03-front-end-load-and-performance-testing.md)             | Later initiative; no current action                                                                                                          |
| Join journey in an in-app browser                        | Automation   | [Improvement 18](../../improvements/18-in-app-browser-join-journey-test.md)                   | Relevant but not a priority; Join may move to Exerp white label; no current action                                                           |
| Business-language quality visibility                     | Ownership    | [Improvement 17](../../improvements/17-business-language-quality-visibility.md)               | Future item; no concrete action                                                                                                              |
| Exploratory tests and loose coverage                     | Automation   | [Improvement 16](../../improvements/16-agentic-ai-test-boilerplate.md)                        | After CH-14 completes, try generating coverage in PRs and via skills; not started                                                            |
| CI/CD quality gate model                                 | Automation   | [Improvement 14](../../improvements/14-ci-cd-quality-gate-model.md)                           | Relevant next year, but not a priority; no current action                                                                                    |
| QA Chapter reset as an open Testing Chapter              | People       | [Improvement 13](../../improvements/13-qa-chapter-reset.md)                                   | Relevant next year, but not a priority; no current action                                                                                    |
| Flat QA structure                                        | People       | [Improvement 22](../../improvements/22-flat-qa-structure.md)                                  | Next-year plan — make it happen/agree it/sign it off; no substeps or card added                                                              |
| Exerp/Pico test boundaries clarified for the 2027 scope  | Automation   | [Challenge 10](../../challenges/10-pico-source-of-truth-and-exerp-dependent-test-strategy.md) | Relevant future work; blocked pending confirmed boundaries and QA remit ([CH-13](../../challenges/13-2027-business-direction-transition.md)) |

## Legacy

_Added 2026-11-16 at AC's review of every record. Kept for reference, not planned: no cards, no roadmap duty, left out of the stale report. Each record has a Legacy Value note. Revive by giving it a real status and horizon again. The work may carry into early February 2027, which is the main reason to revive._

| Outcome                                    | Focus      | Carried by                                                            | Status                                                                    |
| ------------------------------------------ | ---------- | --------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| Backend test pack covers priority services | Automation | [Improvement 11](../../improvements/11-backend-test-pack-coverage.md) | Legacy — may be needed later; frontend is the priority; no current action |

## Historical Reference: 30-Day Close-Out

The day-30 close-out listed coverage register, environment/test-data baseline, QA flow baseline, direct-report deep dives, E2E knowledge transfer, and Chapter purpose. This is an onboarding reference, not a current task list; use the horizon rows and record `Next action`/roadmaps for confirmed work. The original plan remains in [30-day-plan.md](30-day-plan.md).

## Done Or Closed

| Outcome                                                                                          | Carried by                                                                            | Result                                                                                                                     |
| ------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| Mobile automation platform decided (Appium)                                                      | [Challenge 01](../../challenges/01-mobile-automation-strategy.md)                     | Resolved 2026-10-15 — achievement logged                                                                                   |
| Working within in-house architecture decisions                                                   | [Challenge 03](../../challenges/03-in-house-architecture-decisions.md)                | Closed as accepted 2026-10-15 — no outcome to log                                                                          |
| Web QA capacity and accountability                                                               | [Challenge 04](../../challenges/04-web-qa-capacity-and-accountability.md)             | Closed 2026-10-27 — TMW on Web, DA owning Portal member creation; monitoring is BAU — achievement and team evidence logged |
| BrowserStack renewal: about $3k saving negotiated; licence runs one more year, not renewed after | [Improvement 10](../../improvements/10-browserstack-renewal-and-device-strategy.md)   | Done 2026-11-16 — achievement logged                                                                                       |
| Staging SRE checks piloted and basic checks dashboard implemented                                | [Improvement 01](../../improvements/01-staging-monitoring-and-alerting-ownership.md)  | Closed 2026-12-14 — pilot and dashboard marked Done in the 2026-12-07 sync; future SRE improvements belong in the SRE repo |
| Portal automation added with team guidance                                                       | [Improvement 02](../../improvements/02-dynamic-member-creation-and-test-data.md)      | Closed 2026-12-14 — final PR is in; achievement recorded                                                                   |
| QA growth headroom and talent pipeline                                                           | [Challenge 05](../../challenges/05-qa-growth-headroom-and-talent-pipeline.md)         | Closed 2026-12-14 — superseded by IMP-22; implementation pending                                                           |
| E2E quality ownership and continuity                                                             | [Challenge 07](../../challenges/07-end-to-end-quality-ownership-and-continuity.md)    | Closed 2026-12-14 — superseded by IMP-22; implementation pending                                                           |
| Payments cover by JFG and IY when needed                                                         | [Improvement 07](../../improvements/07-payments-qa-cross-training-and-cover.md)       | Closed 2026-12-14 — achievement recorded; flat structure remains future work in IMP-22                                     |
| Exerp release process standardised across QAs                                                    | [Improvement 09](../../improvements/09-exerp-release-testing-process.md)              | Closed 2026-12-14 — links to the existing CH-12 achievement; no duplicate logged                                           |
| Domain ownership model for automation code                                                       | [Improvement 12](../../improvements/12-domain-ownership-model-for-automation-code.md) | Closed 2026-12-14 — superseded by IMP-22; proposed achievement not logged as delivered                                     |
| Hiring, onboarding and QA talent pipeline                                                        | [Improvement 15](../../improvements/15-hiring-onboarding-and-qa-talent-pipeline.md)   | Closed 2026-12-14 — superseded by IMP-22; no hiring/onboarding outcome recorded as delivered                               |
