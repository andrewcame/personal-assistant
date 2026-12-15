---
id: IMP-02
tag: Member data
type: improvement
status: done
horizon: none
updated: 2026-12-14
pillars: [P5]
focus: [automation]
jd: [JD-06]
goals: []
links: [CH-10, CH-13]
people: []
outcome: achievement
---

# Improvement 02 — Dynamic Member Creation And Automated Test Data Architecture

## Context

- E2E and front-end test automation across Pico and Exerp suffer from static, brittle, or drifting test data (members in incorrect membership states, PIN conflicts, Exerp state desync).
- Sourcing and dynamically creating test members in required states is critical for trusted, repeatable automation runs and continuous CI/CD gating.
- Originating discussion: In-office leadership session (2026-09-11) and Technical Lead Payments discovery call (2026-09-11).
- Discovery evidence: [Software Engineering Manager - Pico architecture (2026-09-14)](../context/discovery-calls/2026-09-14-sem-pico-architecture.md).

## Objective

- Submit and agree an architectural proposal for dynamic test member creation and state provisioning via the Tech Challenges Board; implement reliable tooling/APIs for QA test packs.

## Related

- Goal(s): [goals/2026.md](../goals/2026.md)
- Role pillar(s): [5. Test Infrastructure, Environments & Data](../context/role-pillars.md), [4. Automation Trust & Reliability](../context/role-pillars.md), [8. Business-Critical Journey Protection](../context/role-pillars.md)
- Originating recommendation: Self / Leadership in-office discussion

## Actions & Progress

### 2026-09-11

- Identified need for dynamic member creation and formal architectural backing.
- Agreed to route the requirement through the Tech Challenges Board to establish tech direction with engineering architects before implementation.

### 2026-09-14

- **Observed in Pico architecture discovery:** Internal member lookup and sourcing members in known states are viable scope using the currently available member and subscription data.
- **Observed limitation:** Creating a fresh member that is fully usable for real login remains blocked by the payments/Exerp integration gap. The current Supergraph cannot access payments/Exerp data, so a newly created member would be in debt.
- **Requirement clarified:** Test scenarios that consume or alter member state need disposable state. Cancellation is one example: the test must be able to use a member whose state can safely be changed without contaminating other tests or environments.
- **Requirement clarified:** Pico and Exerp state must remain consistent for any sourced or provisioned member; state drift is not an acceptable success condition.
- **Not decided:** A new Supergraph or direct Exerp API integration are possible future technical approaches, but neither is an agreed architecture.

### 2026-10-13

- Environments discussion leaning towards one Exerp test environment per brand, shared by previews and staging ([notes](../context/discovery-calls/2026-10-13-environments-exerp-per-brand.md)).
- **Implication:** previews and staging would share member records in PureGym Test. Disposable, dynamically created or reserved members become a prerequisite for reliable preview automation, strengthening the case for the Portal member-creation scope tracked under this improvement.
- Payments is still not connected in the proposal, so the fully usable fresh-member limitation recorded on 2026-09-14 remains.

### 2026-10-15

- Portal member-creation work was sequenced to start after DA's current work; kick-off/refinement with the Lead QAs was to agree the approach first.

### 2026-10-16 (ideas triage)

_From the Ideas triage on 2026-10-16 ([ideas log](../state/ideas-log.md))._

- **Payload (CMS) data in dev and staging:** who owns it? With no Product function, are we testing with real data or placeholders? Likely placeholders — the strategy should make sure we always test realistically.
- **Exerp data refresh approach (for IMP-02.7):** seed data weekly, search for data at run time by criteria, or create data in each test run? Move away from hardcoded data.
- **Test data generation:** this was done in CAPI before — can it run on a regular basis again?

### 2026-11-10 (2027 direction preview)

Source: [Leadership Direction, 2026-11-10](../context/leadership-direction.md); tracked in [CH-13](../challenges/13-2027-business-direction-transition.md).

- The Portal member creation initiative is active, so AC will **see it out** (IMP-02.8). The wider test-data architecture steps (IMP-02.5 to IMP-02.7) stay in Later, parked until CH-13 shows what of our ecosystem remains.

### 2026-12-02

- AC: the last Portal member-creation ticket is an observe step owned by DA, not an AC task. Added IMP-02.9 as the first-up step (doing, owner DA); its Notion card is "Monitor DA delivering last Portal member-creation ticket" in To Do.

### 2026-12-14 — closed

- AC confirmed the final PR is in and closed IMP-02. The achievement is recorded as “Guided the team to add portal automation”; no PR identifier or work date was supplied.
- The wider cross-team test-data architecture discussion was not confirmed complete as part of this delivery; its remaining direction is not tracked as an open IMP-02 task. Exerp/Pico test boundaries remain covered by [CH-10](../challenges/10-pico-source-of-truth-and-exerp-dependent-test-strategy.md).

## Proposed Direction

_Proposal for engineering discussion, not an architectural decision._

- Define a skeleton initiative around internal-only member lookup and state sourcing first, including the required member states, disposal/reset expectations, and Pico/Exerp consistency checks.
- Separate requirements for fresh, fully usable member creation from this initial scope and retain the payments/Exerp dependency explicitly.
- Take the requirements to the Backend Chapter to shape and test the technical direction before submitting or committing to an implementation approach.

### 2026-11-27

- AC: DA is on the last ticket of Portal member creation (per the comments on the card), nearing completion; IMP-02 stays in Now. Card "Monitor DA working on member creation initiative" is Done; AC then asked for IMP-02.8 to be marked done: the initiative is on its last ticket and the monitoring card is closed. IMP-02.8 marked done. No first-up step remains (IMP-02.5 to IMP-02.7 are parked pending CH-13); close-out (outcome: achievement, evidence, both or none) to be decided once DA delivers the last ticket.

## Roadmap

| ID       | Step                                                                                    | Owner | Depends on | Status  | Card                                                     |
| -------- | --------------------------------------------------------------------------------------- | ----- | ---------- | ------- | -------------------------------------------------------- |
| IMP-02.1 | Agree Tech Challenges Board route for member creation                                   | AC    | —          | done    | —                                                        |
| IMP-02.2 | Clarify scope and limits in Pico architecture discovery                                 | AC    | —          | done    | —                                                        |
| IMP-02.3 | Scope Portal Web MVP as a Jira initiative                                               | AC    | IMP-02.2   | done    | —                                                        |
| IMP-02.4 | Draft lookup, state-sourcing and disposable-state requirements                          | DA    | IMP-02.2   | done    | —                                                        |
| IMP-02.5 | Shape requirements with the Backend Chapter                                             | AC    | IMP-02.4   | dropped | —                                                        |
| IMP-02.6 | Propose architecture through the Tech Challenges Board                                  | AC    | IMP-02.5   | dropped | —                                                        |
| IMP-02.7 | Agree cross-team test data strategy beyond Portal MVP                                   | AC    | IMP-02.6   | dropped | —                                                        |
| IMP-02.8 | Monitor DA delivering Portal member creation (last ticket)                              | DA    | IMP-02.4   | done    | Monitor DA working on member creation initiative         |
| IMP-02.9 | Observe DA delivering the last Portal member-creation ticket (monitored, not AC's task) | DA    | —          | done    | Monitor DA delivering last Portal member-creation ticket |

## Status & Next Action

**Status:** Done — the Portal automation final PR is in, as confirmed by AC; the delivery was tracked as a Jira initiative under this improvement.

**Next action:** None set; no user-confirmed task is currently recorded.

## Outcome

- Achievement: [Guided the team to add portal automation](../achievements/2026.md).
