---
id: IMP-18
tag: In-app Join test
type: improvement
status: not-started
horizon: later
updated: 2026-12-14
pillars: [P4, P8]
focus: [automation]
jd: [JD-05]
goals: []
links: [IMP-02, IMP-10, IMP-14, CH-10, CH-13]
people: []
---

# Improvement 18 — Join Journey Test Through Facebook And Instagram In-App Browsers

## Context

- Paid social (Facebook and Instagram adverts and promotions) sends members to Pico Join inside the app's own in-app browser, not Safari or Chrome. Our front-end tests only run the Join journey in a normal browser, so we do not know a member can actually join the way a promotion sends them.
- Prompted by a recent `/cart.js` error that members saw only in these in-app browsers. The aim is not to catch that one bug; it is to make the Join journey run as simulated Facebook and Instagram traffic and confirm a member can join.
- Join may move to Exerp white label under [CH-13](../challenges/13-2027-business-direction-transition.md), so whether this is needed remains uncertain.
- Source: AC idea, 2026-11-10. Related records: IMP-11 (backend test pack), IMP-03 (front-end load and performance), and IMP-10 (mobile device strategy).

## Objective

- If Join remains relevant to the owned frontend, consider whether an in-app browser test is useful. This is future work, not an approved design or current action.

## Related

- Role pillar(s): [P4 Automation Trust & Reliability](../context/role-pillars.md), [P8 Business-Critical Journey Protection](../context/role-pillars.md)
- Originating recommendation: self (AC idea)
- Related: [IMP-02 — Dynamic Member Creation And Automated Test Data Architecture](02-dynamic-member-creation-and-test-data.md) (a Join run creates a real member), [CH-10 — Pico Source-Of-Truth And Exerp-Dependent Test Strategy](../challenges/10-pico-source-of-truth-and-exerp-dependent-test-strategy.md) (Join can break reliance on Exerp, but has failed before), [IMP-10 — BrowserStack Renewal And Mobile Device Strategy](10-browserstack-renewal-and-device-strategy.md) (real-device option), [IMP-14 — CI/CD Quality Gate Model](14-ci-cd-quality-gate-model.md) (where it runs)
## Actions & Progress

### 2026-11-16 (legacy review)

- Moved to legacy at AC's review of every record under the 2027 transition. AC's 2026-12-14 decision retains it as later work, not a current priority.

### 2026-11-10

- Opened from AC's idea. Decision: new improvement, Later (Now is near its limit and delivery will need a Jira initiative).
- Unconfirmed design notes: a custom user agent on a normal browser engine would not reproduce the real in-app WebView; a pass would be regression evidence, not proof. A real-device check inside the real app was identified as a possible source of truth.
- Other unconfirmed test ideas were to use the final landing URL with campaign parameters, run only on staging because Join creates real member sessions, and capture current user-agent strings from real devices. None is a current task or approved design.

### 2026-12-14

- AC says this remains relevant but is not a priority because Join may move to Exerp white label. No current action is set; the migration scope is not confirmed.

## Roadmap

| ID | Step | Owner | Depends on | Status | Card |
| --- | ---- | ----- | ---------- | ------ | ---- |

## Status & Next Action

**Status:** Not started — relevant but not a priority; whether Join moves to Exerp white label is unconfirmed.

**Next action:** None.

## Outcome

- Completed:
- Result:
