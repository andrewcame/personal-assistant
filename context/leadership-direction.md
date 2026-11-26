# Leadership Direction

This file captures themes, missions, and priorities from leadership at director level or above, including GL, equivalent leaders, and their managers. Sources can include 1:1s, leadership calls, organisational updates, and other material authored or presented by someone in that group.

It is **not** a task list. Tasks live in Notion. This is for themes and signals that should influence how the role is focused and how ideas are validated.

The idea-validator agent should load this file alongside the job spec and the [horizons plan](my-role/horizons.md) when sense-checking ideas.

## Standing Themes (as at 2026-11-10)

Durable direction distilled from all entries, including [archived ones](archive/leadership-direction-2026-q3.md). Dates point to the source entries.

- **2027 direction (preview, not confirmed)** — web and app technology moves to a third party; the team pivots to building agentic workflows for other areas of the business. The earlier expectation that the team would manage none of the systems is uncertain: retained frontend scope and ownership remain provisional. Protect peak and migrate safely while preparing for the next direction. (2026-11-10, AC update 2026-11-25, GL discussion reported 2026-11-26)
- **Business pillars: Grow, Simplify, Improve** — Grow means more gyms and members (US organic and franchise, Switzerland after the latest acquisition; smaller, varied formats; older franchise markets deprioritised). Simplify and Improve sit with the CTTO, who is AI-led and speed-focused; the COO wants lean cost and a strong growth story. Cross-department communication supports the "no product" decision. (2026-10-21)
- **2027 direction (provisional; partly superseded 2026-11-10)** — finish the sunset tail (tech debt), roll out to other brands (assumed), grow organically mainly in the US, and use Microsoft Foundry for agentic workflows and automation across PureGym once capacity frees up. Mostly assumed, not announced. (2026-11-02)
- **Microsite sunset is the gating priority** — the CTTO (recorded as CTO in earlier entries) expects account and bookings microsites to be gone by end of 2026 (team forecast: March 2027), and it is the standing answer to resourcing, promotion, and investment questions. (2026-09-11, 2026-09-30)
- **Morale and progression sit behind microsite sunset** — progression and investment are held until sunset, while low morale makes it harder; treat sunset as the unlock narrative and show visible progress against it. (2026-09-30)
- **In-house technical ownership, closer to the business** — a more autonomous engineering function with direct stakeholder relationships, faster decisions, ownership pushed down, and the Tech Lead Chapter in place of the architecture council; QA takes custody of staging alerting. (2026-07-29, 2026-09-03, 2026-09-11)
- **Pace with proportionate quality** — fewer, more valuable tests mapped to member-critical journeys; test when a feature is ready rather than every micro-deploy, backed by deterministic regression and leadership-owned risk; front-end-first while services migrate. (2026-09-07, 2026-09-11, 2026-09-30)
- **Paired AI-assisted delivery** — pairs of engineers take larger initiatives with AI (including AI-written tests) and hand QA something more complete; the QA engagement model has to change with it. (2026-09-11, 2026-09-30)
- **AI with accountability** — adopt AI quickly but selectively, tie it to measurable outcomes and a connected data spine, and keep human accountability for risk, quality, and member experience. (2026-07-29, 2026-08-11)
- **Foundations after firefighting** — environments, test data, staging health, and front-end performance (a nightly staging run) so problems are caught by monitoring, not members. (2026-09-07, 2026-09-15, 2026-09-17)
- **Purposeful visibility** — a fortnightly 1:1 rhythm with GL and leadership reporting that explains quality, risk, and readiness for decisions rather than activity. (2026-09-07, 2026-09-15)

## How To Add An Entry

- **Date** — when you heard it
- **Source** — who said or published it and in what context (for example, a 1:1, leadership call, or podcast)
- **Theme** — the mission or direction in their words or close to it
- **Implication** — what this means for current focus, if clear
- **My read** — personal reaction, where there is one worth keeping; optional

Add new entries at the top of **Entries** (newest first). Entries older than about six weeks roll up quarterly into [`archive/`](archive/README.md); refresh **Standing Themes** when they move. If a new entry changes earlier direction, add `**Supersedes:** <date/heading>` to it and `_Superseded by <date>_` under the older heading, rather than deleting it.

### Leadership Scope

Include material from anyone at director level or above. This includes GL, leaders at an equivalent level, and the director's manager or more senior leaders. It is not limited to the director himself. Log the durable theme and its implication rather than a transcript or routine meeting notes. Material from below this level belongs in the more relevant team, discovery, ways-of-working, or notes file unless it directly records a signal from someone in scope.

## Decision Lens

Use these questions when shaping or assessing work, especially decisions involving QA, technology, AI, or ways of working:

- **Member value** — What member outcome does this improve or protect? Can the connection be made explicit?
- **Business enablement** — Does this help PureGym grow, improve, simplify, or expand into new markets without creating avoidable operating complexity?
- **Quality at speed** — What is the smallest proportionate quality approach that gives confidence without slowing a valuable decision unnecessarily?
- **Repeatability** — Does this create a reliable capability, pattern, or evidence base that can work across markets, products, or future acquisitions?
- **Ownership** — Who can make the decision, and are we giving the people closest to the work enough responsibility and context to act?
- **AI with accountability** — Could AI remove toil or improve thinking here? If so, how will people verify the output and remain accountable for risk, quality, and member experience?
- **People and purpose** — Does this preserve focus, learning, connection, and meaningful responsibility as the way of working changes?

The leadership signal behind these tests is that QA should help PureGym move quickly without making member experience, expansion, or operational reliability fragile. Quality is therefore part of making growth repeatable, not friction added after the fact.

---

## Entries

### Reported 2026-11-26 — migration QA and a shared agentic QA approach

- **Date** — reported 2026-11-26; call date not specified.
- **Source** — AC's account of a call with GL (Group Software Engineering Director).
- **Theme** — GL suggested AC meet LC, who leads the Exerp migration project, to offer QA help and establish where the team could contribute. UAT coordination, checks and an automation framework are possibilities, not agreed scope.
- **Theme** — AC and GL discussed experimental AI-driven checks of brochure content's look and feel, routing and responsiveness as content changes.
- **Theme** — For agentic business workflows, validate outcomes, user experience and hallucinations; explore a shared QA harness and alignment across teams. MP partnering with Finance is a possible application of his payments experience, not an agreed assignment.
- **Implication** — [IMP-21 Exerp migration QA](../improvements/21-exerp-migration-qa-support.md) carries outreach and scoping; [CH-14 Frontend automation](../challenges/14-frontend-automation-new-architecture.md) covers the brochure idea; [IMP-19 Agentic QA](../improvements/19-qa-in-agentic-business-workflows.md) covers testing agentic workflows.

### 2026-11-10 — 2027 direction preview: web and app tech to a third party; team pivots to agentic workflows

- **Date** — 2026-11-10
- **Source** — A preview of the 2027 business direction shared with AC. Not formally announced; expected to be confirmed around the end of 2026.
- **Theme** — 1. **All web and app technology is to be managed by a third party.**
- **Theme** — 2. **The team pivots to building agentic workflows for other areas of the business.** Consistent with the Foundry item in the 2026-11-02 entry, but the pivot is now for the team itself rather than spare capacity.
- **Theme** — 3. **For the rest of 2026, "get done what we can"**: leave things in a good place. Which parts the third party will take on and maintain is not yet known.
- **Implication** — Driving Theme changed provisionally (AC agreed 2026-11-10) from "get off the microsites" to "leave it in a good place"; see [horizons.md](my-role/horizons.md). The open questions and the triage of live records are tracked in [CH-13](../challenges/13-2027-business-direction-transition.md).
- **Implication** — Agentic-workflow capability (IMP-05 Assistant) moves to Next so it is ready for 2027.
- **Supersedes:** 2026-11-02 items 1 and 4 in part (sunset tail and spare-capacity framing).
- **My read** — Whatever the final direction, the team will not manage any of the systems. The decision is not "what do we look after" but "what of our ecosystem remains".

_This ownership expectation is uncertain following AC's 2026-11-25 update: frontend support may continue; scope and ownership remain unconfirmed._

### 2026-11-02 — 2027 direction taking shape: sunset tail, other brands, US growth, Foundry-led agentic automation

- **Date** — 2026-11-02 (heard on or just before this date; the tech leadership workshop was "yesterday", i.e. about 2026-11-01)
- **Source** — AC's understanding of the early 2027 steer from engineering leadership; the Foundry item is from the tech leadership team's workshop with the UK Managing Director (UKMD). Not formally announced. Items 2 and 3 are assumed rather than confirmed.
- **Theme** — 1. **Finish the microsite sunset.** By 2027 it is assumed to be mostly done, so what remains is tech-debt clean-up (confirmed as intent; scope assumed).
- **Theme** — 2. **Roll out to other brands.** Not confirmed; assumed.
- **Theme** — 3. **Big organic growth, mainly in the US.** Consistent with the Grow pillar (2026-10-21).
- **Theme** — 4. **Use Microsoft Foundry to deliver agentic workflows and automation across PureGym.** In the workshop's words: the tech leadership team "started mapping out the use of Foundry to deliver agentic workflows and automation at PureGym in preparation for capacity to become available". Engineering's skills are to be used to speed up other areas of the business once microsite sunset frees capacity.
- **Implication** — Possible Driving Theme change (for AC to decide; not updated): "get off the microsites" is expected to shrink to a tail in 2027, with the next themes being multi-brand and US scale (repeatable quality for openings and new brands) and agentic automation. Nothing changes for 2026 while sunset is still the gate.
- **Implication** — QA is likely to be asked how to test and release agents built for other departments, not only software built by Engineering. Background and a proposed approach are in [the research brief](research/2026-11-02-foundry-agentic-workflows-qa.md). Possible destination for any work: a new improvement, once AC decides it is worth doing (not created).
- **Implication** — Brand rollout and US growth strengthen the repeatability lens (see CH-10 Pico source of truth and Exerp-dependent test strategy, and IMP-06 QA knowledge and coverage baseline) but need no new work until confirmed.
- **My read** — Not recorded yet.

_Partly superseded by 2026-11-10 (2027 direction preview)._

### 2026-10-21 — Annual conference and awards: business pillars from the CEO, COO and CTTO

- **Date** — 2026-10-21 (conference and awards ceremony, Wednesday)
- **Source** — Annual conference presentations by the CEO, COO and CTTO, plus a department-mixed table exercise
- **Theme** — Three business pillars: **Grow, Simplify, Improve**. Grow is about opening more gyms (more gyms = more members = more money). The big targets this year are the US estate (organic *and* franchise) and Switzerland, where another gym company was just bought. The CEO is strongly motivated by member growth through openings, so the ability to scale and support new openings matters.
- **Theme** — Direction shift: the older franchise markets (the old US and KSA/UAE franchises) were not generating enough money and are not a focus. Organic growth is, using smaller, more varied gym formats to maximise members.
- **Theme** — Simplify and Improve are the CTTO's objectives. He is strongly AI-led: AI-generated videos, AI already in property search, and a "do it in six months, but I want it quicker" emphasis on speed. Engineering (web and app) was not named. His remit is broad, which reads as the engineering leaders (GL, GH, DJ and me) being expected to drive engineering culture.
- **Theme** — The COO (a former CFO) is motivated by cash gains: staying lean, keeping costs low, and having a credible growth story through a cost-of-living squeeze.
- **Theme** — The CTTO stressed cross-department communication (a table exercise with one person per department, then "how did we do?"). This supports the earlier "no product" decision. AI leads the way.
- **Implication** — No change to the Driving Theme (get off the microsites); the business direction has not moved much since the last signals. Scalable, repeatable quality that supports openings and new markets (US, Switzerland) is the growth lens; lean cost and speed are the COO and CTTO lenses on the QA approach.
- **Implication** — Expect pressure on speed and AI use to continue. The QA approach needs to say explicitly how it balances speed and quality and where AI is used with accountability (see [CH-11](../challenges/11-qa-engagement-in-ai-paired-initiative-delivery.md), [CH-10](../challenges/10-pico-source-of-truth-and-exerp-dependent-test-strategy.md)).
- **My read** — Engineering was absent from the headlines, so culture and direction for engineering are ours to set.

### Undated — CIO priorities (recorded 2026-10-16)

- **Date** — not recorded; captured on AC's Ideas page and logged at the 2026-10-16 triage
- **Source** — the CIO (role per AC)
- **Theme** — Priorities: a better Join journey; quicker response to a member; markets own their performance; AI is not a separate thing, it is a tool.
- **Theme** — "Fly in formation": not everyone doing the same thing, but everyone understanding what we are doing; learn from each other; one business.
- **Implication** — Supports the existing themes on member-critical journeys and AI with accountability; market ownership of performance is a lens for test strategy by market (see [CH-10](../challenges/10-pico-source-of-truth-and-exerp-dependent-test-strategy.md)).

### 2026-09-30 — Leadership call: sunsetting microsites as the gateway to everything else

- **Date** — 2026-09-30
- **Source** — Leadership call with GL (Group Software Engineering Director), DJ (Head of Delivery), GH (Head of Software Engineering); reflecting the CTO's standing position
- **Theme** — the CTO's consistent response to any conversation about resourcing, promotions, growth work, or new investment is "we need to get off the microsites." Sunsetting the legacy microsites has become the single precondition gating almost everything else, and in practice acts as a blinker on other activity.
- **Theme** — Morale is a live counter-pressure. After a recent all-hands, people openly posted in chat about feeling demoralised, wanting better pay, and worrying about job security. This creates a difficult loop: the things that would improve morale (progression, investment, growth work) are held behind microsite sunset, while low morale makes the migration harder to deliver at pace.
- **Theme** — The emerging technical approach is a Pico-fronted adapter to the legacy stack. Pico becomes the front-end experience for everything, with an adapter that calls the old Business Gateway platform for services not yet fully migrated. Business Gateway continues to own those business rules and updates Exerp, which in turn flows back into Pico. This lets the front end move to 100% Portal/Pico far faster than a full backend migration would allow.
- **Theme** — Delivery style is being deliberately changed to accelerate: fewer granular tickets, less sequential "tiny change → test → QA → deploy" work, and instead pairs of engineers taking on larger initiatives using AI (including AI-written tests), pulling SMEs in at the right moments, and handing QA something more complete and better scaffolded to test.
- **Implication (QA)** — A front-end-first test strategy is acceptable and sensible for this period. The routing underneath (direct Pico vs Business Gateway adapter) is largely irrelevant to the member-facing assertion; what matters is that the Pico Portal journey works and that Exerp ends up correctly updated. Backend test depth expands naturally as services migrate off the adapter — sequence backend coverage behind migration progress rather than trying to cover the adapter path.
- **Implication (delivery)** — The QA engagement model has to change with the delivery model. With two engineers driving a larger AI-assisted initiative, the open question is *when* QA engages and *how*, rather than QA sitting at the end of each granular ticket. Captured as [Challenge 11](../challenges/11-qa-engagement-in-ai-paired-initiative-delivery.md) and reflected in the [QA operating model](../ways-of-working/qa-team-operating-model.md#qa-engagement-in-paired-ai-assisted-initiative-delivery).
- **Implication (people)** — Treat microsite sunset as the unlock narrative, not just a migration. Being explicit with the team that progression and investment sit on the other side of it — and showing visible progress against it — is currently the most direct lever on morale available to me.

### 2026-09-17 — Follow-up touch-base with GL

- **Date** — 2026-09-17
- **Source** — 1:1 with GL (Group Software Engineering Director)
- **Theme** — GL offered support on the Web 3 visibility expectation. He also recognised that embedding new cultural ways of working across the wider team takes time, and that extending current interim support may be needed to protect that.
- **Theme** — Once through the immediate firefighting, the expectation is to shift focus onto strategic foundations — starting with staging environments and test data. Allocate pieces of the environment/test-data work to DA (GL sponsoring).
- **Implication** — Balance short-term firefighting with a deliberate move toward sponsored strategic work once capacity allows; the environments/test-data initiative is a genuine strategic need and also supports DA's agreed development goals.
- **Implication** — I am meeting the engineering lead shortly to work through delivery strategies for the interim period; feed the outcome back into Challenge 04's short-term plan.

### 2026-09-15 — Weekly Senior Leadership Call

- **Date** — 2026-09-15
- **Source** — Weekly Engineering Senior Leadership Meeting: me, GL (Software Engineering Director), GH (Head of Software Engineering), DJ (Head of Delivery)
- **Theme** — Getting better at spotting signals when things are going wrong is a shared priority. A recent front-end usage-creep issue was caught by members reporting it rather than by monitoring, which is the wrong way round. Front-end load/performance testing is now recognised as a real gap alongside the backend load testing already being considered.
- **Theme** — GL suggested a nightly performance run, potentially on staging, as a pragmatic alternative to a dedicated load test environment — ramping the Exerp test instance overnight to meet demand and reviewing results each morning alongside existing staging/app alerting. This could also justify retiring the unused Southampton satellite Exerp test instance once staging is validated as the de facto UK load test environment.
- **Theme** — GH wants the agenda for this months monthly engineering all-hands to revisit ways of working across teams, prompted by a conflict/issue-resolution challenge in one web team this week.
- **Implication** — Treat front-end load/performance testing and the nightly staging performance run as a concrete improvement to scope, sequenced UK-first before considering brand/multi-market variants or retiring Southampton capacity.
- **Implication** — Prepare content for the all-hands (progress, direction of travel) and support the ways-of-working reset prompted by this week's team conflict.

### 2026-09-11 — In-office leadership sessions: pace, risk acceptance, resourcing, and infrastructure

- **Date** — 2026-09-11
- **Source** — In-office leadership trip and strategy discussions (Engineering Leadership, me, Principal Software Engineer)
- **Theme** — the CTO has set an explicit expectation to be completely off the account and bookings microsites by the end of the year, against team forecasts pointing to end of March 2027. Engineering is adopting creative delivery approaches to close that gap, starting with grouping backend changes first and enabling front-end pages once foundational pieces are in place.
- **Theme** — A proposal for QA to evolve from "test everything all the time on every micro-deploy" to "test when a feature is ready to go live or when all constituent parts are assembled." This requires explicit leadership acceptance of intermediate delivery risk, counterbalanced by deterministic automated regression, and reduces test duplication and deployment churn.
- **Theme** — Resourcing: placement options for the returning contractor: Web or Apps. Placing them in Apps would accelerate Appium automation and add App QA capacity.
- **Theme** — Infrastructure ownership: an offer for QA to take on staging alerting and first-responder triage, relieving stretched DevEx and Platform engineers and giving QA operational grip on its core testing environment. Separately, dynamic member creation and test-data tooling to be routed through the Tech Challenges Board for architectural backing rather than built as an isolated workaround.
- **Implication** — This is the origin point of the delivery-model change that the [2026-09-30 leadership call](#2026-09-30--leadership-call-sunsetting-microsites-as-the-gateway-to-everything-else) later extended into paired, AI-assisted initiative delivery. The batch/feature-ready testing model only works if the regression safety net is genuinely deterministic, and the risk of finding integration defects later must be formally owned at leadership level rather than absorbed quietly by QA.
- **Implication** — Owning staging alerting turns QA from passive complainant into active custodian of its own biggest bottleneck. Tracked as [Improvement 01](../improvements/01-staging-monitoring-and-alerting-ownership.md); test data as [Improvement 02](../improvements/02-dynamic-member-creation-and-test-data.md); the resourcing and Website QA capacity question as [Challenge 04](../challenges/04-web-qa-capacity-and-accountability.md).

### 2026-09-07 — First 1:1 with GL

- **Date** — 2026-09-07
- **Source** — 1:1 with GL (Group Software Engineering Director)
- **Theme** — The immediate expectation is focused, proportionate progress rather than trying to solve every quality problem at once. GL encouraged taking care of personal wellbeing, starting with tactical improvements that can make an immediate difference, and developing the larger strategic foundations in parallel, including environments. He is available between the planned fortnightly 1:1s when support is needed, particularly around the first significant strategic change.
- **Theme** — Quality should be experienced more like a member experiences it, especially on mobile. The direction is to identify fewer, more valuable tests rather than accumulate broad coverage without clear value. Business-critical journeys should be made visible and used to communicate business readiness, with tests mapped to the risks and outcomes that matter.
- **Theme** — Leadership visibility should be purposeful and useful rather than reporting for its own sake. GL wants visible ownership of a communication stream that establishes credibility; a future quality report for senior leaders could be valuable if it explains quality, risk, and readiness in a way that supports decisions.
- **Theme** — Automation is worthwhile where it adds business value, but it is expensive to create and maintain. The right balance is to understand the value and risk of each functional area first, then use that to decide where automated tests provide meaningful confidence.
- **Theme** — The Web 3 mission is focused on the Portal. The immediate capability question for DA is therefore becoming familiar with the Portal and its member journeys, rather than treating Web 3 as an abstract or broad technology area. There may be useful overlap with Payments and Mobile because MP and TMW work on features that connect to or intersect with Portal journeys.
- **Implication** — Work should be framed at two levels: small tactical changes that improve information flow, member realism, and immediate confidence, alongside a focused strategy for environments, critical journeys, automation value, and business readiness. Use the first visible wins to build trust and create a credible basis for wider change.
- **Implication** — A fortnightly leadership conversation is the default rhythm, with direct contact when a decision or strategic change needs support. The role should make progress visible through useful evidence and communication, while keeping the emphasis on outcomes, member value, and decisions rather than activity metrics.
- **Implication** — Support DA with a practical Portal familiarisation path and use shared Portal-related journeys to create learning and collaboration across Website, Payments, and Mobile. Validate the overlap through the planned deep dives rather than assuming that platform adjacency automatically provides the required knowledge.

### 2026-09-03 — Organisational reshuffle: closer to the business and more in-house technical ownership

- **Date** — 2026-09-03
- **Source** — Engineering director update following the organisational reshuffle
- **Theme** — The new structure brings engineering closer to the business and to decision makers who can maximise the impact of the team's work. The organisation should operate as a more autonomous function, drawing on its own expertise, collaborating directly, and making sensible decisions at pace. The broad architecture is in place, with Operations and Security supporting the function; specific architectural, product, or design blockers should be escalated to the named engineering leaders and director. Issues previously taken to the architecture council should now go to the Tech Lead Chapter.
- **Implication** — Build direct, purposeful relationships with business stakeholders rather than relying on a Product intermediary by default, while keeping ownership of priorities and decisions explicit. Support engineering-led design decisions with lightweight records, shared technical context, and early consideration of quality, operability, security, and testability. Use the Tech Lead Chapter for shared technical challenges without recreating a slow approval forum.

Older entries (before 2026-09-01): [archive/leadership-direction-2026-q3.md](archive/leadership-direction-2026-q3.md).
