---
id: CH-08
tag: Exerp reconciliation
type: challenge
status: legacy
horizon: legacy
updated: 2026-12-14
pillars: [P5, P8]
focus: [automation]
jd: [JD-06]
goals: []
links: []
people: []
---

# Challenge 08 — Exerp Extractor Reconciliation And Data Integrity

---

## Context

Pricing, products, subscriptions, and commercial offerings reach Pico through more than one path. COP manages commercial offerings such as promotions, while prices and products are extracted from Exerp and published into Pico databases before the front end consumes them through a new site build.

The Exerp Extractor is expected to work automatically, but the IT Pricing Manager reports that it does not always extract all data accurately. Production corrections and reconciliation back to Exerp are sometimes required. This creates a risk that Pico can present incomplete or incorrect commercial data even when the source configuration in Exerp is correct.

The process is also slow and asynchronous. A full extract takes approximately an hour because it retrieves all products and prices rather than a scoped subset. Publishing follows, and a front-end site rebuild is then required before the latest data is visible. The complete path can take around 90 minutes. Errors can occur during extraction or publication and may enter a dead-letter queue.

Staging is currently the most realistic shared environment because Configuration tests promotions and campaigns there alongside development and QA. That makes staging useful for validation, but also means its health and configuration need to be reliable enough to expose data-integrity failures before production.

## Legacy Value

- **Legacy from 2026-11-16** (2027 transition, [CH-13](13-2027-business-direction-transition.md)): kept as backlog, not planned.
- **Worth keeping:** Exerp Extractor reconciliation and commercial-data integrity context.
- **Current priority:** AC expects this is unlikely to be reviewed while CH-13 shapes the 2027 direction; other available Pico work is a better use of the remaining time.
- **Revive if:** the 2027 remit or confirmed retained systems make this work relevant.
