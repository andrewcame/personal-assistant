# Private Personal Overview v2

This additive experimental projection does not replace v1, the existing quality board, the suite envelope or the brief. `scripts/overview_private.py` provides `build(root: Path, approvals: dict[str, str], generated_at: str | None = None) -> dict` and `validate(model: dict) -> None` (raises `ValueError` for invalid input). The fictional example is `evals/fixtures/overview-private-v2.json`, its illustrative fictional manifest is `evals/fixtures/overview-approvals-fictional-v1.json`, and fictional source fixtures are in `evals/test_overview_private.py`. No real approval manifest has been created.

**Trust boundary:** output may contain private, untrusted free text. Render only in a private local dashboard when a separate explicit trusted-input policy allows it. Treat the *entire* HTML and embedded JSON as private. Escape text at the rendering boundary; do not evaluate markup or use unsafe HTML injection. Never copy v2 data into the common suite, brief, logs or shared context. A matching digest binds a local approval entry to a particular current string; it does not prove a person reviewed it, that it contains no secrets, identities or team evidence, or that its source is safe. Validation cannot authenticate the producer or verify human approval. A receiver must not infer trust from `audience`, `status`, a digest or schema validity.

This adapter reads only local challenge/improvement records, Upcoming, leadership and industry headings, and discovery-call headings/front matter. It does not read team profiles, people alias files, evidence, snapshots, generated reports, or Notion. Free text is withheld unless its exact field key and SHA-256 digest are present in an explicitly supplied local manifest. That manifest must itself be curated by a user reviewing each field for privacy; no real manifest, review or production access is implied by these fixtures.

## Approval input

The optional `--approvals <path>` file is JSON `{"schema_version": 1, "fields": {"CH-01:title": "<64 lowercase hexadecimal SHA-256>"}}`. Its fields map contains at most 20,000 entries and accepts only:

- `CH-01:title` / `IMP-01:title`;
- `CH-01:step:1` / `IMP-01:step:1`, where the final number is the roadmap step suffix;
- `upcoming:0`, `leadership:0`, `industry:0`, or `conversation:0`, where the zero-based index follows source order (conversations use filename order).

The digest covers the exact extracted UTF-8 string, including punctuation, case, markup and whitespace after the adapter's stated parsing and outer trimming. An approval for different text, an absent approval or a changed source yields `pending` with null text. Overlong, empty, control/format/surrogate-containing text yields `unavailable` and null even if the digest matches. Source reordering may invalidate index approvals; digest matching prevents a different string from inheriting that approval. A matching identical string is not proof of safe context; re-review remains the user's responsibility.

The default without `--approvals` is an empty approval map, never automatic approval. Invalid manifest, invalid version, wrong digest/key or more than 1,000,000 bytes is an error (CLI exit 2). The manifest must not be a symlink. To use the CLI with a fictional source, run `python scripts/overview_private.py --root <fixture-root> --approvals <fictional-manifest>`; without approvals, pass only `--root`. No command here creates a manifest or writes output files.

## JSON contract

Top-level exact fields are `schema_version` (integer 2), `generated_at` (timezone-aware ISO timestamp), `audience` (literal `private-dashboard`), `plan`, `upcoming`, `signals`, `notion`, `provenance`, and `links` (always empty array). Fixed provenance is `{"plan":["challenges","improvements"],"upcoming":["upcoming"],"signals":["leadership","industry","conversations"]}`; it is a source category, not a local filesystem path or URL. `notion` is exactly `{"status":"unavailable","message":"Notion source unavailable"}`. This includes Focus, To Do, Ideas and Notion-derived card matching: no local roadmap step is represented as a Notion card.

`plan`, `upcoming`, and `signals` are independent section objects with exactly `status`, `observed_at`, `freshness`, `items`, `message`. On success, status is `available`, observation is exactly `generated_at`, freshness is `unknown`, items is an array, and message null. On source error, status is `error`, observation and items are null, freshness is `unknown`, message is `Local source unavailable or invalid`. The timestamp is read time, not evidence that content is current. No partial source is presented as an empty successful source. A valid section may still contain pending text. Maximum JSON size is 1,000,000 bytes with ASCII JSON escaping.

Every `reviewed text` value has exactly `status` and `text`: `available` means a nonblank string of at most 300 characters with no Unicode control or format category characters; `pending` or `unavailable` means null. `available` is an adapter assertion based on manifest comparison, not a proof of review.

`plan.items` has at most 200 records, sorted by unique ID. Each item has exactly `id`, `kind`, `horizon`, `record_status`, `title`, `focus`, `roadmap_status`, `steps`, `next_step_id`, `notion_status`:

- ID is `CH-` or `IMP-` and exactly two ASCII digits; kind is the matching `challenge` or `improvement`.
- Horizon is `now`, `next` or `later`. Challenge status is `open` or `active-monitoring`; improvement status is `not-started`, `in-progress`, `on-hold` or `blocked`. Closed/legacy records are omitted.
- `title` is reviewed text. `focus` is a unique array of the record's `people`, `ownership`, `automation`, `productivity` categories; `people` is a category, not identities.
- `roadmap_status` is `unavailable` with null `steps` and `next_step_id` if no roadmap section exists; otherwise `available` with a step array of at most 50 entries (including all non-done/non-dropped steps).
- Each step has exactly `id`, `status`, `description`, `notion_status`; ID is the parent ID, a dot and digits. Status is `doing`, `next`, `later` or `blocked`. Description is reviewed text. `notion_status` is always `unknown`; no owner, card title or ticket is exported. `next_step_id` is the first `doing` step ID, else first `next`, else null, matching the existing board's selection.

`upcoming.items` has at most 200 items in source order, each exactly `{"text": <reviewed text>}`. Text is the Upcoming bullet without its bullet marker. No dates or relationships are inferred from prose.

`signals.items` has at most 200 items, each exactly `{"kind": ..., "date": "YYYY-MM-DD", "title": <reviewed text>}`. Kind is `leadership`, `industry` or `conversation`, grouped in that order. Leadership and industry titles come from dated headings, conversation title from the dated discovery-call heading; body, people, links and evidence are omitted. Counts or missing descriptions are not interpreted as absence of signals.

Links are deliberately unavailable until a reviewed public mapping exists. Full parity, including actual Notion Focus/To Do/Ideas, source reconciliation and safely reviewed rich text, requires later approved source setup and human review. HTML escaping and schema validation alone cannot deliver that privacy guarantee.
