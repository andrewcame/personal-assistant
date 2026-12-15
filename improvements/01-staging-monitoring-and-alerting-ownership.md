---
id: IMP-01
tag: Staging SRE
type: improvement
status: done
horizon: none
updated: 2026-12-14
pillars: [P5]
focus: [productivity]
jd: [JD-06]
goals: []
links: [CH-13]
people: [JT]
outcome: none
---

# Improvement 01 — Staging Monitoring And Alerting Ownership

## Context

- Staging environment instability and silent deployment failures are a recurring bottleneck for E2E testing and release confidence.
- Platform and DevEx engineers are currently stretched and carrying the operational burden of monitoring staging.
- As the QA & Test Engineering Manager, having direct visibility and first-responder responsibility over staging health protects QA's core dependency while relieving pressure on platform peers.
- Originating discussion: In-office leadership session (2026-09-11).
- Discovery evidence: [Software Engineering Manager - Pico architecture (2026-09-14)](../context/discovery-calls/2026-09-14-sem-pico-architecture.md).

## Objective

- Historical objective: establish staging first-response checks and automate the morning checks with human triage.

## Related

- Goal(s): [goals/2026.md](../goals/2026.md)
- Role pillar(s): [5. Test Infrastructure, Environments & Data](../context/role-pillars.md), [4. Automation Trust & Reliability](../context/role-pillars.md)
- Originating recommendation: Self / Leadership in-office discussion

## Actions & Progress

### 2026-11-25

- Revived in Now for peak: AC will resume automating the morning staging checks. Findings and any recovery remain subject to human triage.

### 2026-11-16 (legacy review)

- Moved to legacy at AC's review of every record under the 2027 transition: the new business direction overtakes it. Kept for reference; see Legacy Value below.

### 2026-09-11

- Offered in leadership session to take on staging alerting and first-responder triage to alleviate pressure on DevEx.
- Set up knowledge transfer / walkthrough call with DevEx/Platform to review staging monitoring tooling and alert rules.

### 2026-09-14

- **Observed in Pico architecture discovery:** Existing Grafana Pico Backend dashboards can be reused for staging by selecting the staging environment; new dashboards are not required to begin first-response monitoring.
- **Observed guidance:** First-response checks should include the existing Golden Signals, error, and database-performance dashboards, with the environment filter confirmed before interpreting the result.
- **Observed guidance:** Dead-letter queue (DLQ) investigation should capture the error and relevant context before any recovery action, then be logged and escalated to the appropriate SME for resolution advice.
- **Observed safe recovery sequence:** Where recovery is agreed after investigation, recreate the Kafka DLQ topic because clearing messages was unreliable, then restart the affected consumer pod so it recreates its subscription. This is not a routine "clear the queue" action: preserve evidence and seek awareness/escalation before doing it.

### 2026-10-15

- DevEx/Platform walkthrough completed (by 2026-10-15); nothing materially new beyond the 2026-09-14 guidance.
- AC is currently doing staging first-response checks manually.
- Idea: use Claude to assist or automate the manual SRE checks (dashboard review, DLQ inspection, log entry). Candidate next step, not yet scoped.

### 2026-10-15 (direction)

- The mission is unchanged; the method changes. The morning first-response checks could be run by Claude, while AC (and the team) still own fixing what is found. Tracked as roadmap steps IMP-01.6–7 rather than a separate improvement.

### 2026-10-16

- AC confirmed a separate agreement of the daily routine with DevEx/Platform isn't needed: AC is running the checks manually, and the next step is to automate them with AI and work through the issues found so far (IMP-01.4 dropped).
- Staging DLQ issues found so far (IMP-01.5, from the Notion card):
  - `account.basket.dlq.raw`, `account.membership.dlq.raw` and `account.payment.dlq.raw` are receiving some "production"-tagged messages — use AI to work out why.
  - `brazeadapter.account.dlq.raw` has many errors about config missing in Braze — identify and get fixed.
  - `exerpadapter.extracts.internal.dlq.raw` — check why and when it runs, what it does, and whether it can be disabled in staging if unused; compare with prod.
  - `exerpadapter.product.dlq.raw` — work with JT to learn how to clear and re-run it.

### 2026-11-04

- Notion card "Run staging checks manually" found Done in the 2026-11-04 sync (Flow 6). Roadmap IMP-01.3 marked done; IMP-01.6 (scope Claude-run checks) is the next step.

### 2026-11-09

- Notion card "Speak to PDEX about the staging environment" found Done in the 2026-11-09 sync (Flow 6). Roadmap IMP-01.8 marked done. The Platform Technical Lead discovery call held 2026-11-04 is recorded separately ([2026-11-04 Platform Technical Lead](../context/discovery-calls/2026-11-04-platform-technical-lead-staging-reporting.md)): AE agreed staging should carry more value as a gate. Next cards already exist (IMP-01.5 staging DLQ issues, IMP-01.6 Claude-run checks).

### 2026-11-10 (2027 direction preview)

- Triaged as **leave in a good place** ([CH-13](../challenges/13-2027-business-direction-transition.md)): web and app technology is expected to move to a third party, so the goal is a documented routine and alert runbook that can be handed over. Added IMP-01.9.

### 2026-12-02

- Notion card "Scope Claude running the morning staging checks" found Done in the 2026-12-02 check (Flow 6). Roadmap IMP-01.6 marked done. IMP-01.7 (pilot Claude-run morning checks) is next; its card was not created because the Notion write was refused in this run and is pending AC's OK.

### 2026-12-07

- Notion card "Pilot Claude-run morning staging checks" found Done in the 2026-12-07 sync (Flow 6); roadmap step IMP-01.7 marked done.
- Notion card "Implement a dashboard for the SRE checks, start basic, iterate later" found Done; recorded as completed roadmap step IMP-01.11.
- Open Crashlytics/Big Query card was previously recorded as IMP-01.10. This record no longer tracks it; no completion or Notion change is implied.

### 2026-12-14 — closed

- AC confirmed the personal improvement can close; future SRE improvements belong in the separate SRE repo and are not tracked here.

- **Outcome:** none — no personal achievement is being recorded for this closure. Completed pilot and dashboard work are retained above; follow-on SRE improvements are outside this repository.

## Roadmap

| ID        | Step                                                                              | Owner | Depends on | Status  | Card                                                                 |
| --------- | --------------------------------------------------------------------------------- | ----- | ---------- | ------- | -------------------------------------------------------------------- |
| IMP-01.1  | Offer to own staging first-response triage                                        | AC    | —          | done    | —                                                                    |
| IMP-01.2  | Complete DevEx/Platform monitoring walkthrough                                    | AC    | —          | done    | —                                                                    |
| IMP-01.3  | Run staging first-response checks manually                                        | AC    | IMP-01.2   | done    | —                                                                    |
| IMP-01.4  | Confirm daily first-response routine with DevEx/Platform                          | AC    | IMP-01.2   | dropped | —                                                                    |
| IMP-01.5  | Look into staging DLQ issues                                                      | AC    | —          | dropped | —                                                                    |
| IMP-01.6  | Scope Claude running the morning staging checks (what it reads, what stays human) | AC    | IMP-01.3   | done    | Scope Claude running the morning staging checks                      |
| IMP-01.7  | Pilot Claude-run morning checks; AC triages and fixes findings                    | AC    | IMP-01.6   | done    | Pilot Claude-run morning staging checks                              |
| IMP-01.8  | Speak to PDEX about the staging environment to get control of it                  | AC    | —          | done    | Speak to PDEX about the staging environment                          |
| IMP-01.9  | Write up the daily staging routine and alert runbook so it can be handed over     | AC    | —          | dropped | —                                                                    |
| IMP-01.10 | Get Big Query enabled for Crashlytics so the staging SRE checks can run           | AC    | —          | dropped | —                                                                    |
| IMP-01.11 | Implement a basic dashboard for the SRE checks, iterate later                     | AC    | —          | done    | Implement a dashboard for the SRE checks, start basic, iterate later |

## Status & Next Action

**Status:** Done — the personal improvement is closed. Future SRE improvements are tracked in the separate SRE repo.

**Next action:** None set; no user-confirmed task is currently recorded.

_Superseded 2026-10-16:_ confirm the daily routine with DevEx/Platform first (not needed).

_Superseded 2026-10-15:_ complete the DevEx/Platform walkthrough (done).

## Outcome

- Completed work recorded 2026-12-07: Claude-run morning checks pilot and basic SRE checks dashboard (IMP-01.7, IMP-01.11).
- Logged achievement: none.
