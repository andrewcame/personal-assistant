---
id: IMP-06
tag: Coverage baseline
type: improvement
status: in-progress
horizon: now
updated: 2026-11-25
pillars: [P2]
focus: [automation]
jd: [JD-09]
goals: []
links: [CH-07, IMP-04, CH-13]
people: []
---

# Improvement 06 - QA Knowledge And Coverage Baseline

## Context

- Functional and end-to-end knowledge needs a durable home so that coverage, handoffs, and new-starter onboarding do not depend on individual memory.
- A functional deep dive is being built in Miro. The QA area in Confluence also needs to be tidied and given a clear home for end-to-end results, test scripts, and known caveats.
- Jira placeholders are being established for metrics and automation coverage while a more robust reporting approach is developed. Jira remains the tracking source; Confluence and Miro provide the supporting definitions and functional context.

## Objective

- **Current focus (2026-11-25):** a lightweight view of retained automation coverage, run cadence and results, owners, gaps and unreliable tests.
- Establish a usable functional journey map in Miro and a maintainable QA reference in Confluence for end-to-end results, scripts, caveats, and links to Jira-based metrics and coverage tracking.
- Start with explicit known gaps and named locations; do not wait for an exhaustive catalogue before making the reference useful.

## Related

- Goal(s): [2026 goals](../goals/2026.md) - goals are still to be confirmed
- Role pillar(s): [Knowledge Sharing & Quality Practice](../context/role-pillars.md), [Stakeholder Confidence & Visibility](../context/role-pillars.md)
- Related improvement: [Jira QA Flow Metrics Baseline](04-jira-qa-flow-metrics-baseline.md)
- Related challenge: [Challenge 07 - End-to-End Quality Ownership And Continuity](../challenges/07-end-to-end-quality-ownership-and-continuity.md)
- Originating recommendation: Self

## Actions & Progress

### 2026-11-25

- Revived in Now as a lightweight view of retained automation: packs and journeys covered, run cadence and results, owners, known gaps and unreliable tests. No commitment to Report Portal.

### 2026-11-16 (legacy review)

- Moved to legacy at AC's review of every record under the 2027 transition: the new business direction overtakes it. Kept for reference; see Legacy Value below.

### 2026-10-08

- Functional deep-dive work is underway in Miro.
- QA Confluence tidy-up is planned, including a home for end-to-end results, scripts, and known caveats.
- Jira placeholders for metrics and automation coverage are being set up; the detailed QA flow definitions remain tracked in [Improvement 04](04-jira-qa-flow-metrics-baseline.md).

### 2026-10-16 (ideas triage)

_From the Ideas triage on 2026-10-16 ([ideas log](../state/ideas-log.md))._

- **Cross-cutting apps:** some applications don't sit in one team's remit (e.g. IDS/Login, CEP). They need owned tests rather than fringe coverage from other teams' packs, which also reduces impact when changes are made for markets. Review the existing UI tests and consider switching them to Playwright.
- **Braze and CEP:** can these be automated? What is and isn't covered? Do we test emails and messages following member events?
- **Baseline results:** shoot for green — red should be the exception, not "OK".
- **Web checks:** confirm the quality of the Playwright front-end agents file and agentic work; can accessibility be automated (e.g. axe)? It may already be happening.
- **Backend pack gaps:** moved to [IMP-11](11-backend-test-pack-coverage.md).
- **Documentation:** organise QA notes so knowledge doesn't rely on people's memory — start in Confluence; consider AI documentation search; consolidate docs and to-do lists across teams; build Miro documentation through deep dives with the leads (how we test, what, who owns what, value/risk/coverage), using AI to connect the dots.
- **Shared config:** everyone runs packs locally — document what an `app.config` or `.env` should contain, and where configs are stored (is LastPass the place, and what can QAs access?). Review existing Pico backend tools that QA could use.

### 2026-11-06

- AC moved this improvement from Now to Later: in progress, but less urgent than the other Now work. Its Notion cards (Update Miro functional QA board; Tidy up QA Confluence; Add a Confluence page for links to all E2E results; Create Confluence pages for the manual and automation packs) moved from To Do to Backlog. Steps IMP-06.1 to IMP-06.3 set to next.

## Legacy Value

- **Legacy from 2026-11-16** (2027 transition, [CH-13](../challenges/13-2027-business-direction-transition.md)): kept, not planned. No To Do cards and no roadmap duty; its Notion Backlog cards are closed once their detail is captured here.
- **Worth keeping:** First-pass coverage register (journey, market, repo, owner, cadence, gap)
- **Revive if:** the 2026 work carries into early February 2027, or the 2027 remit makes this relevant again.
- **Notion card detail captured 2026-11-16 (cards archived 2026-11-16):**
  - Card "Create Confluence pages for the manual and automation packs and run status": include when they run, AI-generated coverage, gaps to be confirmed.
  - Card "Update Miro functional QA board": document out the microsite portal; add in all automation repos where coverage exists.
  - Card "Tidy up QA Confluence": explore what Confluence documentation can do and what AI it offers; whether how-to guides should live there. Confluence (QA space) is the home for future docs for now; other options can be investigated later.

## Roadmap

| ID       | Step                                                                             | Owner | Depends on         | Status | Card                                                 |
|----------|----------------------------------------------------------------------------------|-------|--------------------|--------|------------------------------------------------------|
| IMP-06.1 | Build Miro functional QA board (first functional map)                            | AC    | —                  | later  | —                                                    |
| IMP-06.2 | Decide home of QA docs and Confluence structure                                  | AC    | —                  | later  | —                                                    |
| IMP-06.3 | Create Confluence automation links page                                          | AC    | IMP-06.2           | later  | —                                                    |
| IMP-06.4 | Link references to Jira metrics and coverage items                               | AC    | IMP-06.3, IMP-04.2 | later  | —                                                    |
| IMP-06.5 | Draft first-pass coverage register                                               | AC    | IMP-06.1, CH-07.2  | later  | —                                                    |
| IMP-06.6 | Create Confluence pages for the manual and automation packs and their run status | AC    | IMP-06.2           | later  | —                                                    |
| IMP-06.7 | Map retained automation coverage, results, ownership and gaps                    | AC    | —                  | doing  | Map automation coverage, results, ownership and gaps |

## Status & Next Action

_2026-11-10: triaged as **leave in a good place** ([CH-13](../challenges/13-2027-business-direction-transition.md)); superseded by the 2026-11-25 revival above._

**Status:** In progress

**Next action:** Map the retained packs, their coverage, run cadence, results, owners and known gaps (IMP-06.7).

## Outcome

- Completed:
- Logged achievement: [to be added when delivered]
