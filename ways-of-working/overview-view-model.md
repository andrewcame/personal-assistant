# Personal Overview view model v1

This is a separate, additive JSON view model, not the suite envelope or a replacement for the existing dashboards. `scripts/overview_adapter.py` exposes `build(root: Path, generated_at: str | None = None) -> dict` and `validate(model: dict) -> None` (raises `ValueError` for an invalid model). It can also print JSON with `python scripts/overview_adapter.py --root <personal-root>`. The command exits 1 if a local section failed. It does not access Notion or read team profiles, aliases, evidence, snapshots, or generated reports.

The exact fictional example is `evals/fixtures/overview-v1.json`. The strict validator rejects extra fields, unexpected sources, links, identities, unknown enum values, inconsistent state and unsorted or duplicate IDs/dates. Consumers must validate first, reject unknown versions and render values as text, never as HTML.

## Contract

The top level has exactly `schema_version` (integer `1`), `generated_at` (timezone-aware ISO 8601 timestamp), and `sections`. The six required section names are `focus`, `plan`, `todo`, `ideas`, `dates`, and `signals`.

Every section has exactly:

- `status`: `available`, `unavailable`, or `error`.
- `observed_at`: the exact `generated_at` value if available, otherwise null. This is the local read time, **not** the source's update time.
- `freshness`: always `unknown`; reading a local file does not establish how current its contents are.
- `provenance`: ordered objects with exactly `source` and `href`. Source identifiers are fixed below; `href` is always null. No private paths or unreviewed link bases are exported.
- `items`: an array only for an available section; null for an unavailable or failed section. An available empty array is not the same as unavailable.
- `message`: null for available; otherwise one of the fixed messages below. Never expose raw source errors.

| Section | Sources, in order | Items / status |
|---|---|---|
| `focus` | `notion-todo` | Always unavailable, items null, message `Notion source unavailable`. |
| `todo` | `notion-todo` | Always unavailable, items null, message `Notion source unavailable`. |
| `ideas` | `notion-ideas` | Always unavailable, items null, message `Notion source unavailable`. No idea tree is inferred. |
| `plan` | `challenges`, `improvements` | Open Now/Next/Later record metadata only; sorted by ID. |
| `dates` | `upcoming` | Sorted unique explicit ISO dates in the Upcoming section; surrounding text and associated people are omitted. Relative or prose dates are not interpreted. |
| `signals` | `leadership`, `industry`, `conversations` | Three dated-source aggregates, in that order. |

Any local-section read or metadata error produces status `error`, null items and observation, and message `Local source unavailable or invalid`. It is not treated as an empty result.

Plan items are exactly `{"id": "CH-01", "kind": "challenge", "horizon": "now", "record_status": "open", "notion_status": "unknown"}`. IDs match the appropriate `CH-` or `IMP-` prefix plus two ASCII digits. Kind is `challenge` or `improvement`; horizon is `now`, `next`, or `later`. Challenge status is `open` or `active-monitoring`; improvement status is `not-started`, `in-progress`, `on-hold`, or `blocked`. `notion_status` is always `unknown`; record status must not be presented as a card status.

Date items are exactly `{"date": "2040-02-01"}`, with a valid `YYYY-MM-DD` date. Signal items are exactly `{"kind": "leadership", "count": 1, "latest_date": "2040-01-10"}`. The kind is `leadership`, `industry`, or `conversations`; count is a nonnegative integer, and latest_date is a valid ISO date or null exactly when count is zero. Counts are based on dated leadership/industry headings and dated discovery-call front matter, not assessments of importance.

No titles, task text, owner names, aliases, team evidence, arbitrary source text or links are exported. This is deliberately less informative than the existing Quality Leadership Board: detailed focus, tasks, Ideas, plan descriptions, date context and signal text remain pending reviewed source, privacy and rendering boundaries. Notion availability, reconciliation, approved link mapping and richer exports require future work; an unavailable panel must never be shown as an empty or successful board.
