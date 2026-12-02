---
id: CH-13
tag: 2027 transition
type: challenge
status: open
horizon: now
updated: 2026-11-27
pillars: [P1, P6]
focus: [people, ownership]
jd: []
jira: []
outcome:
goals: []
links: [IMP-02, IMP-05, IMP-10, IMP-11, IMP-19, IMP-20, IMP-21, CH-09, CH-14]
people: []
---

# Challenge 13 — 2027 Business Direction Transition

## Context

- On 2026-11-10 AC saw a preview of the 2027 business direction ([Leadership Direction, 2026-11-10](../context/leadership-direction.md)): web and app technology moves to a third party; the QA team pivots to building agentic workflows for other areas of the business; for the rest of 2026 the aim is to "get done what we can" and leave things in a good place.
- It is a preview, not an announcement. AC's understanding on 2026-11-10 was that the team would not manage any of the systems. The 2026-11-25 update below raises possible continued frontend support; future ownership remains unconfirmed.
- It changes the driving theme ([horizons.md](../context/my-role/horizons.md)) and most of the improvement plan.

## The Challenge

- How do we keep delivering useful work for the rest of 2026, and leave things in a good place for whoever owns them next, while the scope of the handover and the team's future remit are unknown?

## Questions To Explore

- What of our ecosystem remains: which test packs, pipelines, environments, tools (e.g. BrowserStack, Report Portal) and documentation the third party keeps, and which are retired?
- When does the handover start, and who leads it on each side?
- What is the QA team's remit in 2027, and what is AC's role?
- What does "a good place" mean for each live record: finished, documented and handed over, or parked?
- Which current skills and tools (this assistant, Foundry, Cloudflare AI) carry over into building agentic workflows?

## Initial Position

- Don't rip up the plan until the direction is confirmed. Triage every live challenge and improvement into **finish** (worth doing whatever happens), **leave in a good place** (stop at a clean, documented checkpoint) or **park** (Later, or close with `outcome: none`).
- Bring the agentic-workflow work forward (IMP-05 Assistant) so capability and evidence are ready for 2027.
- Log outcomes and evidence carefully as records close or reach a checkpoint; EOY reviews are due by 2027-01-15.
- Decisions taken on 2026-11-10: IMP-10 BrowserStack explores a monthly rolling plan; IMP-11 Backend tests is not started and moves to Later; IMP-02 Member data sees the Portal member creation initiative out; CH-09 Mobile coverage has not really started and moves to Later.

### 2026-11-27

- AC: confirming the handover timeline and who leads it (CH-13.3) is not needed in the new world; step dropped and its card removed. CH-13.4 promoted to doing with card "Confirm the QA team's 2027 remit and my role".

## Roadmap

| ID      | Step                                                                                      | Owner | Depends on                | Status  | Ticket | Card                                                        |
|---------|-------------------------------------------------------------------------------------------|-------|---------------------------|---------|--------|-------------------------------------------------------------|
| CH-13.1 | Triage live challenges and improvements: finish, leave in a good place, or park           | AC    | —                         | done    | —      | Triage challenges and improvements for the 2027 transition  |
| CH-13.2 | Find out what of our ecosystem remains (test packs, pipelines, environments, tools, docs) | AC    | —                         | done    | —      | Find out what of our ecosystem remains                      |
| CH-13.3 | Confirm the handover timeline and who leads it on each side                               | AC    | CH-13.2                   | dropped | —      | Confirm the handover timeline and who leads it on each side |
| CH-13.4 | Confirm the QA team's 2027 remit and AC's role                                            | AC    | —                         | doing   | —      | Confirm the QA team's 2027 remit and my role                |
| CH-13.5 | Re-plan the horizons and driving theme for 2027 once the direction is confirmed           | AC    | CH-13.2, CH-13.3, CH-13.4 | later   | —      | —                                                           |

## Status & Next Action

**Status:** Open — migration timing, retained frontend scope, support ownership and handover remain to confirm; see the 2026-11-25 update.

**Next action:** Confirm the QA team's 2027 remit and AC's role (CH-13.4).

## Outcome

_Fill when resolved or closed: where the result landed (achievement or team evidence) and set `outcome:` above (achievement | evidence | both | none)._

## 2026-11-26 Update — migration QA support

- GL suggested AC meet LC, the project manager leading the migration, to offer QA help and establish where the team can support. Scope remains to be agreed; [IMP-21 Exerp migration QA](../improvements/21-exerp-migration-qa-support.md) carries the outreach and follow-up.

## 2026-11-25 Update — peak and revised transition

- AC's current estimate for the UK/CH move from Pico to Exerp white label is February 2027, potentially later, against the original end-of-December target.
- The Pico landing page in `pico.frontend` may remain; AC currently understands Join and Sign In would be Exerp journeys, and the frontend would use Exerp APIs rather than the Pico backend. Continued support of the frontend and its automation is possible; scope and ownership are not confirmed.
- Pico backend improvements are unlikely. Frontend automation may need data from Exerp APIs instead of Supergraph; [CH-14 Frontend automation](14-frontend-automation-new-architecture.md) covers the intended end state.
- The team will support January peak and expects to finish the microsite sunset and remove old services, subject to the actual migration.
- AC's triage: CH-07 E2E continuity remains parked because LM is expected to be around for peak and no new features are planned. CH-10 Pico source of truth stays parked unless Pico backend returns. CH-12 Exerp release risk and IMP-09 Exerp release process stay parked pending confirmed scope; AC has put a process in place for Pico. IMP-12 Domain ownership remains parked because ownership is clear for now and domains may change. IMP-18 In-app Join test waits for confirmed Join scope and ownership; IMP-03 Load testing remains parked for lack of time.
- IMP-02 Member data continues; new IMP-20 Portal E2E follows its member-creation initiative. IMP-01 Staging SRE, IMP-06 Coverage baseline and CH-09 Mobile coverage return to Now with narrowed current work.

## 2026-11-16 Update — ecosystem card Done

- Legacy review (AC, 2026-11-16): every record was reviewed against the new direction. Live: this record, IMP-08, IMP-02 (tracking), IMP-05 and new IMP-19 (Agentic QA); IMP-10 closed; IMP-04, CH-11, IMP-14, IMP-16 and IMP-17 stay in Later as carry-forward candidates; the rest are `legacy`. This supersedes the 2026-11-10 finish / leave-in-a-good-place triage. IMP-10 correction: the renewal could not be cancelled (about $3k saving negotiated; one more year, not renewed after).
- Card "Find out what of our ecosystem remains" moved to Done in Notion; CH-13.2 marked done (Flow 6, Monday brief). CH-13.3 (handover timeline and who leads it) is now the next step; its To Do card was created on 2026-11-16 once AC confirmed.

## 2026-11-13 Update — plan confirmed at the Friday catch-up

- AC: the plan is that everything moves to white label except the PureGym website landing page and content. The member portal, app and join all move to the Exerp white label.
- The rest of 2026 is finishing in-progress work. Pico may need to be resurrected if the business ever reverses the decision; not expected.
- Partly answers CH-13.2: the landing page and content stay with PureGym. The rest of the ecosystem is still to confirm.
- IMP-10 BrowserStack: cancellation requested (no product left to test); see [IMP-10](../improvements/10-browserstack-renewal-and-device-strategy.md).

## 2026-11-10 Update — triage agreed

AC approved the triage of the remaining records:

| Verdict                 | Records                                                                                                                                                                                                                                          |
|-------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Finish                  | IMP-08 Objectives & reviews; CH-07 E2E continuity (refocused on handover documentation, moved to Now); IMP-02 Member data (Portal member creation initiative only)                                                                                |
| Leave in a good place   | IMP-01 Staging SRE (routine and alert runbook); IMP-04 QA metrics (JQL baseline documented, Report Portal not wired); IMP-06 Coverage baseline (handover inventory); IMP-10 BrowserStack (monthly rolling plan)                                    |
| Park (Later)            | IMP-11 Backend tests; CH-09 Mobile coverage; IMP-12 Domain ownership; CH-10 Pico source of truth; CH-12 Exerp release risk; IMP-09 Exerp release process; IMP-07 Payments cover; IMP-03, IMP-13, IMP-14, IMP-15, IMP-17, IMP-18, CH-02, CH-05, CH-08, CH-11 |
| Bring forward           | IMP-05 Assistant (Next); IMP-16 AI test boilerplate flagged as a 2027 pivot candidate                                                                                                                                                             |

- Parked records close with `outcome: none` once CH-13.2 confirms what of our ecosystem remains.

## 2026-11-10 Update — reframed

- AC: whatever the direction, the team will not manage any of the systems, so the question is not "what do we look after" but "what of our ecosystem remains". CH-13.2 and the parked records reworded to match; nothing is expected to restart.
- The Report Portal card stays in Backlog (not archived) in case it is useful in the new set-up. IMP-18 In-app Join test may no longer be relevant; it stays parked in Later.

## 2026-11-10 Update — opened

- Opened from the 2027 direction preview. First four decisions applied (see Initial Position); the remaining records are proposed for triage in chat.
