---
id: IMP-01
tag: Staging SRE
type: improvement
status: in-progress
horizon: now
updated: 2026-12-02
pillars: [P5]
focus: [productivity]
jd: [JD-06]
goals: []
links: [CH-13]
people: [JT]
---

# Improvement 01 — Staging Monitoring And Alerting Ownership

## Context

- Staging environment instability and silent deployment failures are a recurring bottleneck for E2E testing and release confidence.
- Platform and DevEx engineers are currently stretched and carrying the operational burden of monitoring staging.
- As the QA & Test Engineering Manager, having direct visibility and first-responder responsibility over staging health protects QA's core dependency while relieving pressure on platform peers.
- Originating discussion: In-office leadership session (2026-09-11).
- Discovery evidence: [Software Engineering Manager - Pico architecture (2026-09-14)](../context/discovery-calls/2026-09-14-sem-pico-architecture.md).

## Objective

- Onboard to staging monitoring, dashboards, and alerting systems; establish QA-led first-responder triage for staging alerts to detect and resolve test environment issues before they block delivery or reach production.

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

- Notion card "Scope Claude running the morning staging checks" found Done in the 2026-12-02 check (Flow 6). Roadmap IMP-01.6 marked done. IMP-01.7 (pilot Claude-run morning checks) is next; its card was created in To Do on 2026-12-02 after AC's OK.

## Proposed Daily First-Response Routine

_Proposal based on the 2026-09-14 discovery guidance; validate ownership, escalation contacts, and permissions with DevEx/Platform before adopting it._

1. Open the existing Grafana Pico Backend dashboards, select the staging environment, and review Golden Signals, errors, and database performance.
2. Inspect the staging DLQ when dashboard signals or test failures indicate a possible asynchronous-processing issue; capture the error and relevant context before changing queue or consumer state.
3. Record findings in the agreed local log, including the environment, time, observed signal, error evidence, impact, and escalation/outcome.
4. Escalate actionable findings to the appropriate SME. If DLQ recovery is agreed, recreate the Kafka DLQ topic and then restart the affected consumer pod; verify that the consumer recreates its subscription.

## Legacy Value

- **Legacy from 2026-11-16** (2027 transition, [CH-13](../challenges/13-2027-business-direction-transition.md)): kept, not planned. No To Do cards and no roadmap duty; its Notion Backlog cards are closed once their detail is captured here.
- **Worth keeping:** Staging monitoring and alerting has a clear owner and daily routine
- **Revive if:** the 2026 work carries into early February 2027, or the 2027 remit makes this relevant again.
- **Notion card detail captured 2026-11-16 (cards archived 2026-11-16):**
  - Card "Look into staging DLQ issues": account.basket.dlq.raw, account.membership.dlq.raw and account.payment.dlq.raw see some "production"-tagged messages (use AI to work out why); brazeadapter.account.dlq.raw has many errors from missing Braze config (identify and get fixed); exerpadapter.extracts.internal.dlq.raw (check why and when it runs, what it does, whether it can be disabled in staging, compare to prod); exerpadapter.product.dlq.raw (ask JT to show how to clear and re-run it).
  - Card "Write up the staging routine and alert runbook for handover": document the daily staging checks, dashboards, DLQ handling and escalation so it can be handed over. Card "Scope Claude running the morning staging checks": no detail beyond the title.

## Roadmap

| ID       | Step                                                                              | Owner | Depends on | Status  | Card                                            |
| -------- | --------------------------------------------------------------------------------- | ----- | ---------- | ------- | ----------------------------------------------- |
| IMP-01.1 | Offer to own staging first-response triage                                        | AC    | —          | done    | —                                               |
| IMP-01.2 | Complete DevEx/Platform monitoring walkthrough                                    | AC    | —          | done    | —                                               |
| IMP-01.3 | Run staging first-response checks manually                                        | AC    | IMP-01.2   | done    | —                                               |
| IMP-01.4 | Confirm daily first-response routine with DevEx/Platform                          | AC    | IMP-01.2   | dropped | —                                               |
| IMP-01.5 | Look into staging DLQ issues                                                      | AC    | —          | later   | —                                               |
| IMP-01.6 | Scope Claude running the morning staging checks (what it reads, what stays human) | AC    | IMP-01.3   | done    | Scope Claude running the morning staging checks |
| IMP-01.7 | Pilot Claude-run morning checks; AC triages and fixes findings                    | AC    | IMP-01.6   | next    | Pilot Claude-run morning staging checks         |
| IMP-01.8 | Speak to PDEX about the staging environment to get control of it                  | AC    | —          | done    | Speak to PDEX about the staging environment     |
| IMP-01.9 | Write up the daily staging routine and alert runbook so it can be handed over     | AC    | —          | later   | —                                               |

## Status & Next Action

**Status:** In progress — revived for peak on 2026-11-25.

**Next action:** Pilot Claude-run morning checks, AC triaging and fixing findings (IMP-01.7, AC's last task on this record; Notion card "Pilot Claude-run morning staging checks" is in To Do).

_Superseded 2026-10-16:_ confirm the daily routine with DevEx/Platform first (not needed).

_Superseded 2026-10-15:_ complete the DevEx/Platform walkthrough (done).

## Outcome

- Completed: 
- Logged achievement: 
