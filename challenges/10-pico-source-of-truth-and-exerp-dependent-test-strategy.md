---
id: CH-10
tag: Pico source of truth
type: challenge
status: open
horizon: later
updated: 2026-12-14
pillars: [P4, P5]
focus: [automation]
jd: [JD-06, JD-09]
goals: []
links: [CH-08, IMP-02, IMP-11, IMP-14, CH-13]
people: [LMo, AE]
---

# Challenge 10 — Pico Source-Of-Truth And Exerp-Dependent Test Strategy

---

## Context

The following describes the platform and test-strategy discussion when this challenge was opened on 2026-09-25; the current 2027 scope remains unconfirmed (see Current Scope below).

Pico was originally designed around a clear philosophy: Pico should be the source of truth for its domain, external systems should be isolated behind adapters where possible, and Pico's own behaviour should be tested without making Exerp, IDS, or other dependencies prerequisites for most automated checks. This remains a valuable architectural direction. It supports fast, deterministic tests and avoids making the platform's quality signal dependent on an external system's availability or implementation.

The platform as implemented does not follow that model consistently. Some journeys can remain Pico-first, but others materially depend on Exerp confirmation, responses, or events. For example, the cancellation flow waits for Exerp to confirm the cancellation. Person creation and order flows also produce Exerp-originated events that Pico consumes through the Exerp adapter, including `person created`, extended-attribute changes, and order updates.

This creates competing design philosophies in practice. A fully mocked approach can show that Pico behaves correctly against its expected contract, but cannot show that Pico handles the responses and signals the real Exerp dependency actually produces. Conversely, treating Exerp as a universal real-test dependency makes feedback slower and more fragile, introduces environment cost, and risks validating Exerp rather than Pico.

The current multi-tenant estate makes the environment question harder. Dedicated non-production Exerp instances for every brand would be expensive as the estate grows, yet the UK flagship platform needs dependable end-to-end coverage across preview, staging, and production. Static shared test data further amplifies the problem through collisions, drift, and unclear preconditions.

## Challenge

How do we apply Pico's source-of-truth philosophy without ignoring the real Exerp dependencies built into current member and commercial journeys, so that QA has trustworthy evidence of Pico behaviour without creating an unaffordable, brittle, real-Exerp test estate across every tenant?

## Current Scope

AC considers this relevant future work: understand how to test Exerp, what Exerp will cover, and what Pico will retain in the future model. The Exerp/Pico boundaries are not yet known, so this is not a current priority. The 2027 remit and transition remain tracked in [CH-13](13-2027-business-direction-transition.md); no implementation approach or test work is agreed here.

## 2026-10-21 Update — Conference Conversation

Source: [2026-10-21 annual conference team conversations](../context/discovery-calls/2026-10-21-annual-conference-team-conversations.md).

- LMo (Technical Lead, Pico architect) favours leaning on production testing through SRE with mocking; AC favours real integration. GL agreed with both. It is a disagreement, not a blocker, and the two can coexist.
- AC's position: no "no real QA with Exerp" until later, as that still feels risky. This matches the existing tiered model (Pico-first mocks by default, a small number of deliberate real-Exerp journeys).
- Follow-up: research wider industry practice on this for distributed systems (CH-10.9) before the test-tier rules are agreed (CH-10.5).
- **Research done (CH-10.9, 2026-10-23):** logged as an [industry signal](../context/industry-signals.md). Mocks by default is mainstream but doubles need verifying against the real service; production testing complements rather than replaces pre-production testing; keep real-dependency tests few. Sources are older and about owned services, and nothing covers payments.
- **AC's position on the tiers (feeds CH-10.5 / CH-10.6):** in the front end, Exerp cannot be decoupled (Portal auth and synchronous calls such as cancel). The Join journey can break the reliance, but that has failed before (members never getting a subscription). In the backend, keep select real-Exerp integration tests, flagged in the packs, which may not block releases but run overnight and flag issues. Fleshing this out is tracked in IMP-11.5.
- **Exerp simulator precedent (2026-10-23):** Dootrix mocked Exerp for the bookings service by building an Exerp simulator, and LMo noted it was a good test tool. Real-Exerp testing in that work was manual. AC's view: automate what is manual, and layer the tests; better to have tests and not enable them than to need them and not have them. The simulator is a candidate for the mock tier alongside the real-Exerp tier.
- **Agent-built simulators (2026-11-02):** a [2026 practitioner account](../context/industry-signals.md) describes StrongDM having coding agents generate simulations of Slack, Jira and Okta from public API docs and client libraries, so tests ran without rate limits at near-zero marginal cost. One company and secondhand, but it makes the mock tier cheap to build. The fidelity risk still applies: a simulator built from documentation can drift from the real service, which is what the real-Exerp tier and periodic contract checks are for. Unchecked: whether the Exerp documentation we hold is enough to generate one.
- **AC's position: layers by environment and blocking power (2026-11-02, feeds CH-10.5):** the simulated-versus-real debate does not need a winner. Keep several layers, some real e2e, some mocked, some lower level, spread across environments and each gated by a different release-blocking capacity (what blocks a release, what runs overnight and alerts). Starting point to test: preview uses less Exerp integration (mostly mocked or simulated), while staging and prod use real Exerp. This extends the tiered model above and still needs the per-tier rules in CH-10.5.

## 2026-11-04 Update — Platform Technical Lead

Source: [2026-11-04 Platform Technical Lead](../context/discovery-calls/2026-11-04-platform-technical-lead-staging-reporting.md).

- **Second Platform voice on staging versus prod (feeds CH-10.5):** AC and AE agreed that staging should carry more value. Testing in prod and robust mechanisms are good, but the business does not want things going wrong in prod, so staging must catch them. Layers are the answer: tagged tests, some run in staging, some in prod, with overnight and always-on runs.
- **Staging soak (idea from AE):** after merge, a change deploys to staging and is held for a set time (for example an hour) while tests run and monitoring watches, then promotes to prod. It has to be balanced against delivery speed. Tracked as IMP-14.2 under the CI/CD gate model, not here.
- **Sequence:** backend coverage in staging first (IMP-11 Backend tests), so the staging tier has something to run. This supports the "layers by environment and blocking power" position above; it does not settle the tier rules.

## 2026-10-16 Update — Ideas Triage

_From the Ideas triage on 2026-10-16 ([ideas log](../state/ideas-log.md))._

- **Previews and environment health (feeds CH-10.8):** previews can be a pain. Options: extend the environment-deployment plans with a preview health and schema-status check, or extend AC's own backend tooling. Monitor preview reliability, and check how often it occurs first. Could a backend tester run an environment-stability check before picking up a ticket?
- **Execution strategy (feeds CH-10.5):** what runs on preview vs staging vs prod, and when.
- **Exerp test config by market:** test has drifted from what each prod market looks like by configuring every market the same. Lean into each market's nuance in the breadth of scenarios.
- **Cross-brand edge cases and copy-back:** e.g. logging into Ireland as a UK member on the same Exerp; Exerp copy-back protections.
- **Parked:** Pico backend deploys everything at once, first to staging (needing a coordinator to check all parts deployed) then prod (race conditions as parts deploy in different orders). Not a QA item and aspirational for now; raise later if it becomes relevant.

## Actions & Progress

### 2026-12-14 — review

- AC confirmed this remains relevant as future work, but is not a priority while the Exerp/Pico boundaries are unknown. CH-13 tracks the wider 2027 remit and transition.

## Roadmap

| ID      | Step                                                                                                      | Owner | Depends on | Status  | Card |
| ------- | --------------------------------------------------------------------------------------------------------- | ----- | ---------- | ------- | ---- |
| CH-10.1 | Review environments direction: one Exerp test per brand                                                   | AC    | —          | done    | —    |
| CH-10.2 | Propose QA impact measures for SOW step 4                                                                 | AC    | CH-10.8    | dropped | —    |
| CH-10.3 | Raise data isolation and event opt-in design questions                                                    | AC    | CH-10.1    | dropped | —    |
| CH-10.4 | Map high-risk journeys by dependency type                                                                 | AC    | —          | dropped | —    |
| CH-10.6 | Run one real-Exerp PoC journey with dynamic data                                                          | AC    | —          | dropped | —    |
| CH-10.8 | Pull environment metrics (via Claude, separate from Jira team metrics) showing the problem                | AC    | CH-10.1    | dropped | —    |
| CH-10.9 | Research industry practice: test in production/SRE vs mocking vs real integration for distributed systems | AC    | —          | done    | —    |

## Status & Next Action

**Status:** Open — relevant future work, not a current priority. The Exerp/Pico boundaries and the 2027 remit are not confirmed.

**Next action:** None set; no user-confirmed task is currently recorded.

## 2026-10-13 Update — Environments Discussion

Source: [2026-10-13 environments discussion](../context/discovery-calls/2026-10-13-environments-exerp-per-brand.md).

- **Direction (not yet confirmed as a decision):** one Exerp test environment per test brand, as with the microsites. Previews move off PG DEV TEST onto PureGym Test, shared with staging. Exerp is configured once per brand.
- An **Exerp Event Broadcaster** would fan each Exerp event out to the staging and preview adapters; **pico.deployment** would stand up full FE/Supergraph/BE previews per ticket. Payments integration (Kafka access on AKS) is the open blocker.
- **Effect on this challenge at the time:** this appeared to give the multi-tenant environment question a working answer — a shared real Exerp per brand rather than per environment — and raised two QA risks: shared data between previews and staging, and events reaching environments they don't belong to. This does not establish the Exerp/Pico boundaries in the 2027 model.
- **Effect on the test-tier model:** unchanged. Pico-first mocks remain the default; real-Exerp journeys now have a consistent target (PureGym Test) in both preview and staging.

## Related

- [IMP-11 — Backend Test Pack Coverage](../improvements/11-backend-test-pack-coverage.md) — maps gaps in Pico backend service coverage; this challenge defines how much testing should use Exerp versus internal, mocked testing.
- [2026-09-25 Technical Lead, Pico backend / legacy portal architecture](../context/discovery-calls/2026-09-25-technical-lead-pico-backend-legacy-architecture.md) — source discussion on original Pico intent, static data, test boundaries, and the UK environment need.
- [2026-09-17 Principal Engineer SRE / Pico backend testing strategy](../context/discovery-calls/2026-09-17-principal-engineer-pico-backend-testing-strategy.md) — evidence for using selected real-Exerp journeys with Pico-owned assertion boundaries.
- [Improvement 02 - Dynamic Member Creation And Automated Test Data Architecture](../improvements/02-dynamic-member-creation-and-test-data.md) — current initiative addressing static, drifting, and brittle automation data.
- [Challenge 08 - Exerp Extractor Reconciliation And Data Integrity](08-exerp-extractor-reconciliation-and-data-integrity.md) — distinct commercial-data extraction and reconciliation concern; this challenge addresses transactional dependency boundaries and test strategy.
