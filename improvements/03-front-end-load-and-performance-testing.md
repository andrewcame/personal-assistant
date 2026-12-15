---
id: IMP-03
tag: Load testing
type: improvement
status: not-started
horizon: later
updated: 2026-12-14
pillars: [P7]
focus: [automation]
jd: [JD-11]
goals: []
links: []
people: [GL, GH, DJ]
---

# Improvement 03 — Front-End Load And Performance Testing

## Context

- A recent front-end issue saw app usage creep up with no monitoring in place to catch it; members reported the problem before we did.
- Current front-end/browser-based testing loads a single journey and closes the browser, which doesn't resemble sustained usage patterns (e.g. memory growth over time) that a real performance/load scenario would expose.
- Backend load testing is already being considered; front-end load/performance testing had not been, until raised in this session.
- Originating discussion: Weekly Engineering Senior Leadership Meeting (2026-09-15), with GL, GH, and DJ. See [context/leadership-direction.md](../context/leadership-direction.md#2026-09-15--weekly-senior-leadership-call).

## Objective

- Stand up front-end load/performance testing, anchored by a nightly performance run on staging (GL's suggestion) rather than a dedicated load test environment: ramp the Exerp test instance overnight to meet demand, and review results each morning alongside existing staging/app alerting.
- Once staging is validated as the de facto UK load test environment, retire the unused Southampton satellite Exerp test instance as a cost saving. Sequence this after validation, and revisit brand/multi-market considerations later — UK first.

## Related

- Goal(s): [goals/2026.md](../goals/2026.md)
- Role pillar(s): [7. Non-Functional Quality & Resilience](../context/role-pillars.md), [5. Test Infrastructure, Environments & Data](../context/role-pillars.md)
- Originating recommendation: GL (Software Engineering Director), via Weekly Senior Leadership Meeting

## Actions & Progress

### 2026-12-14 (review)

- AC confirmed this remains a later, lower-priority initiative.

### 2026-11-16 (earlier review)

- Moved to legacy at AC's review under the 2027 transition. This disposition was superseded by AC's 2026-12-14 decision to retain it as later work.

### 2026-09-15

- Raised in Senior Leadership Meeting as a new gap distinct from backend load testing; agreed as a candidate improvement to action.

### 2026-10-16 (ideas triage)

_From the Ideas triage on 2026-10-16 ([ideas log](../state/ideas-log.md))._

- **Always-on staging traffic:** run a low, steady volume of joiners through staging so it behaves more realistically and surfaces issues. Risk: Exerp test data will need purging, or compute will eventually run out.
- **Measuring slowness:** how do we catch issues like "gym slowness" in QA, and measure page slowness smartly (load time and similar)?
- **Get ahead of incidents:** performance testing is currently reactive. Check that prod alerting is in place.

### 2026-11-04 (Platform Technical Lead discovery)

Source: [2026-11-04 Platform Technical Lead](../context/discovery-calls/2026-11-04-platform-technical-lead-staging-reporting.md).

- AC and AE aligned on layers: prod testing and staging testing both matter, tests are tagged so some run in staging and some in prod, and the direction is to run tests all the time overnight, with load testing. This supports the nightly staging run in IMP-03.1, which needs staging to be valuable first (backend coverage, IMP-11 Backend tests).

## Priority

- AC confirmed on 2026-12-14 that this is a later initiative and lower priority. It is not started; no current next action is set.

## Roadmap

| ID | Step | Owner | Depends on | Status | Card |
| --- | ---- | ----- | ---------- | ------ | ---- |

## Status & Next Action

**Status:** Not started

**Next action:** None set; no user-confirmed task is currently recorded.

## Outcome

- Completed: YYYY-MM-DD
- Logged achievement: [link once written via Capture]
