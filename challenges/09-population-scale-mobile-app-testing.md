---
id: CH-09
tag: Mobile coverage
type: challenge
status: open
horizon: now
updated: 2026-11-26
pillars: [P4, P8]
focus: [automation]
jd: [JD-05]
jira: [APP-352, APP-353]
goals: []
links: [CH-01, CH-13]
people: []
---

# Challenge 09 — Appropriate And Reliable Mobile App Test Coverage

_Renamed 2026-10-27 from "Population-Scale Mobile App Testing And Low-Incidence Defects". The scope is now general mobile coverage and reliability; population-scale testing is Phase 2._

---

## Context

The Mobile App is live, but only a small part of it has automated coverage, and the tests that exist are not yet reliable. The Appium framework is built but has only a few tests, held back by app-side issues (defects, PKCE, view hierarchy, automation IDs) and competing priorities. The team relies heavily on manual regression, and recent member-facing production issues have shown the risk.

[Jira initiative brief — AI-led Appium first pass](../context/jira-initiatives/02-appium-ai-led-first-pass.md) (earlier ID INI-02) delivers the first phase: stabilise the existing tests, get them running reliably in the pipelines, then extend coverage to high-value, high-risk journeys.

### Phase 2 — Population-Scale Testing And Low-Incidence Defects

Current Mobile App testing is primarily functional and singular. A tester may exercise a feature across only three or four locally available devices, proving that individual functions and selected journeys work under a small number of known conditions.

The Appium pipeline adds repeatable automated coverage, but its suites do not currently run at enough volume, frequency, or behavioural diversity to reproduce defects that affect only a small proportion of members. A defect affecting 8% of the member base can therefore remain difficult to observe in testing even though it has a meaningful production impact.

Members collectively exercise the app at production scale and in more varied ways than the current test model. They bring different devices, operating-system versions, account histories, membership states, data combinations, journey sequences, timings, retries, interruptions, and patterns of repeated use. This creates population-level failure modes that may not appear when a tester proves each function once against stable data and a small device set.

This concern is related to [Challenge 01 — Mobile Automation Strategy](01-mobile-automation-strategy.md), but is distinct from the choice or mechanics of an automation framework. Appium, Maestro, or another tool could all execute tests without resolving the underlying problem if execution remains low-volume, uses narrow behavioural patterns, and repeatedly exercises the same data and member states.

## Challenge

How do we give the Mobile App appropriate automated coverage that passes reliably, and then grow it into a strategy that catches defects only a minority of members hit?

**Phase 1 — sort the existing tests out (Jira epics APP-352, APP-353):** stabilise the existing Appium tests, get them passing reliably in the pipelines, and extend coverage to the journeys members use most and that carry the most risk.

**Phase 2 — population-scale testing:** how do we build a Mobile App test strategy that can detect low-incidence defects before members encounter them, by exercising the app at sufficient scale and across representative patterns of usage, data regeneration, and state variation?

The strategy needs to move beyond proving that isolated functions work and create evidence that member journeys remain reliable across:

- a representative range of devices and operating-system versions
- varied member, membership, gym, payment, and account states
- regenerated or deliberately mutated test data rather than repeatedly reused stable records
- different journey sequences, timings, retries, interruptions, and repeat usage
- enough executions to make defects affecting a small percentage of members observable
- combinations of app, API, integration, environment, and data conditions that may produce intermittent failures

## Questions To Explore

_The questions below are for Phase 2. Phase 1 scope and questions sit in the [Jira brief](../context/jira-initiatives/02-appium-ai-led-first-pass.md)._

### Scale And Detection

- What execution volume is needed to give a reasonable chance of detecting a defect that affects 8% of members?
- How often should priority journeys run to expose intermittent or state-dependent failures?
- Which journeys justify population-style repeated execution rather than a single pass per build or release?
- How should pass rates, intermittent failures, and failure clusters be reported so that low-incidence signals are not dismissed as test noise?

### Representative Usage Patterns

- Which production usage patterns differ most from the clean, linear journeys used in functional testing?
- What combinations of retries, abandoned journeys, backgrounding, network interruption, repeated actions, and return visits should be represented?
- Can production telemetry identify the device, operating-system, account-state, and journey patterns associated with escaped defects?
- How should privacy-safe production evidence inform the test population without copying sensitive member data?

### Data Regeneration And State Variation

- Which member and membership states must be generated for each run rather than maintained as a small pool of fixed test accounts?
- How can test data be created, mutated, expired, and reset reliably across the app and its dependent systems?
- Which defects depend on account history or state transitions that a newly created member cannot reproduce?
- Can scenario generation vary data while retaining enough control to diagnose and replay a failure?

### Devices, Environments, And Execution Model

- What role should local devices, managed device farms, simulators or emulators, and controlled physical-device estates each play?
- Which environment constraints currently prevent higher-volume or parallel execution?
- Can the pipeline run representative scenarios concurrently without test-data collisions or shared-state interference?
- How do we separate genuine low-incidence product failures from device-farm, environment, or automation instability?

### Evidence And Prioritisation

- Which recent member-reported defects passed functional testing but would have been detectable through greater scale or variation?
- What defect incidence, member impact, and journey criticality should trigger investment in population-scale coverage?
- What is the smallest proof of concept that can show whether repeated, varied execution finds failures missed by the current approach?
- How should findings feed back into lower test layers, observability, and product design rather than remain only as larger Appium suites?

## Initial Position

_2026-11-25: the current implementation scope is Android for the simplified app, assigned to AC. The initiative retains Android and iOS in its overall scope; revisit iOS after Android coverage. Population-scale work remains later._

Reliable basic coverage comes first. Population-scale testing adds little while the existing tests fail for app, framework or pipeline reasons, so Phase 2 waits until Phase 1 has a stable pack running in the pipelines.

Passing a function on a few devices is necessary evidence, but it is not evidence that the app will behave reliably across the member population. The strategy should retain focused functional testing while adding a population-oriented layer for the journeys where low-incidence failure has meaningful member or business impact.

The first step should not be to multiply the same tests unchanged. Repetition will add limited value if every run uses the same member state, data, sequence, and timing. A useful proof of concept should combine controlled variation with enough executions to expose intermittent behaviour, while preserving the seed, data, device, state, and journey trace needed to reproduce a failure.

Production telemetry and escaped-defect evidence should guide scenario selection. The aim is not to reproduce the entire member base in test, but to identify representative cohorts and high-risk state combinations, then use repeated execution to make uncommon failures visible before release.

## 2026-11-10 Update — 2027 direction preview

- Web and app technology is expected to move to a third party in 2027 ([Leadership Direction, 2026-11-10](../context/leadership-direction.md); tracked in [CH-13](13-2027-business-direction-transition.md)). Phase 1 has not really started and is unlikely to, so this challenge moved to Later. CH-09.6 moved to later and its card moved to Backlog. Revisit or close once the handover scope is known.

## 2026-11-04 Update

- The app simplification tickets have been received (CH-09.9 done). The next task is to kick off the first Jira epic — stabilise and baseline the existing Appium tests (CH-09.6, APP-352); its card is in To Do. The third epic (simpler tests for functionality not changing) can now be scoped.

## 2026-10-16 Update — Ideas Triage

_From the Ideas triage on 2026-10-16 ([ideas log](../state/ideas-log.md))._

- Current app issues keep unearthing defects that have always been there; each fix reveals another. They are hard to find in QA because testing is functional rather than like the app is used.
- Question: how can we test on prod, alpha and beta builds?

## Legacy Value

- **Legacy from 2026-11-16** (2027 transition, [CH-13](../challenges/13-2027-business-direction-transition.md)): kept, not planned. No To Do cards and no roadmap duty; its Notion Backlog cards are closed once their detail is captured here.
- **Worth keeping:** Mobile App has appropriate, reliable test coverage (Phase 1: stabilise existing tests; Phase 2: population-scale testing)
- **Revive if:** the 2026 work carries into early February 2027, or the 2027 remit makes this relevant again.


## Actions & Progress

### 2026-11-25

- Revived in Now. Rescope the Appium initiative around the current simplified app, keeping both Android and iOS in the overall initiative but limiting current work to Android, owned by AC. Decide whether to reopen iOS after Android coverage is in place.

### 2026-11-26

- CH-09.12 rescoping the Appium initiative is done. Start CH-09.13 implementing Android coverage for the simplified app, targeting around 10 tests.

### 2026-11-16 (legacy review)

- Moved to legacy at AC's review of every record under the 2027 transition: the new business direction overtakes it. Kept for reference; see Legacy Value below.

## Roadmap

| ID       | Step                                                                                                                        | Owner | Depends on                | Status | Ticket  | Card                                             |
|----------|-----------------------------------------------------------------------------------------------------------------------------|-------|---------------------------|--------|---------|--------------------------------------------------|
| CH-09.1  | Phase 2: Analyse a recent low-incidence escaped app defect                                                                  | AC    | CH-09.8                   | later  | —       | —                                                |
| CH-09.2  | Phase 2: Define PoC journey, member states and variations                                                                   | AC    | CH-09.1                   | later  | —       | —                                                |
| CH-09.3  | Phase 2: Set execution count and frequency for target incidence                                                             | AC    | CH-09.2                   | later  | —       | —                                                |
| CH-09.4  | Phase 2: Confirm per-run data generation and replay evidence                                                                | AC    | CH-09.2                   | later  | —       | —                                                |
| CH-09.5  | Phase 2: Run PoC through the existing Appium pipeline                                                                       | AC    | CH-09.3, CH-09.4, CH-09.6 | later  | —       | —                                                |
| CH-09.6  | Phase 1: Stabilise and baseline existing Appium tests (epic 1)                                                              | AC    | —                         | later  | APP-352 | —                                                |
| CH-09.7  | Phase 1: Optimise pipeline runs for maximum value and benefit (epic 2)                                                      | AC    | CH-09.6                   | later  | APP-353 | —                                                |
| CH-09.8  | Phase 1: Write simpler Appium tests for functionality not changing in the app simplification work (epic 3, not yet written) | AC    | CH-09.6                   | later  | —       | —                                                |
| CH-09.9  | Phase 1: Receive the app simplification tickets so the third epic can be scoped                                             | AC    | —                         | done   | —       | —                                                |
| CH-09.10 | Phase 1: Adopt dynamic member creation for the app's web journeys                                                           | AC    | IMP-02.8                  | later  | —       | —                                                |
| CH-09.11 | Phase 1: Document remaining coverage after the first pass and define the follow-on                                          | AC    | CH-09.7                   | later  | —       | —                                                |
| CH-09.12 | Rescope the Appium initiative for the simplified app: Android now, revisit iOS after coverage                               | AC    | —                         | done   | —       | Rescope Appium initiative for the simplified app |
| CH-09.13 | Implement Android coverage for the simplified app                                                                           | AC    | CH-09.12                  | doing  | —       | Implement Android coverage for the simplified app |
| CH-09.14 | Decide whether to reopen iOS coverage after the Android coverage is in place                                                | AC    | CH-09.13                  | later  | —       | —                                                |

## Status & Next Action

**Status:** Open — revived in Now on 2026-11-25; Android is the current implementation scope for the simplified app, with iOS retained in the overall initiative for a later decision.

**Next action (Phase 1):** Implement Android coverage for the simplified app (CH-09.13), targeting around 10 tests; revisit iOS after Android coverage.

**Next action (Phase 2, later):**

1. Select a recent escaped Mobile App defect, ideally one affecting a known minority such as 8% of members, and identify the conditions associated with it.
2. Define one critical journey and a small set of representative member states, data variations, device profiles, and behavioural variations for a proof of concept.
3. Establish the execution count and frequency needed to make the target incidence reasonably observable.
4. Confirm how each run will generate or mutate data and record enough evidence to replay failures.
5. Run the proof of concept through the existing Appium pipeline before deciding whether framework, environment, device-farm, or infrastructure changes are required.

**Watch for:**

- Higher test counts being treated as sufficient without meaningful state or behaviour variation.
- Fixed test accounts masking defects caused by account history, regeneration, or state transitions.
- Intermittent product failures being classified as automation noise without investigation.
- Device and environment diversity being increased without enough diagnostics to reproduce failures.
- Framework discussions displacing the more fundamental question of representative scale and usage.

## Related

- [Jira initiative brief — AI-led Appium first pass](../context/jira-initiatives/02-appium-ai-led-first-pass.md) — delivers Phase 1.
- [Challenge 01 — Mobile Automation Strategy (Appium vs Maestro)](01-mobile-automation-strategy.md) — addresses framework direction, ownership, and layered automation; this challenge addresses execution scale, representative population behaviour, varied state and data, and low-incidence defect detection.
