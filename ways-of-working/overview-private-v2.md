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

## Experimental v3 projection

`scripts/overview_notion.py` exposes an **offline projection function**,
`project(v2, inventory, observation, policy)`. It leaves v2 unchanged, produces
a separate v3 model, projects approved open-card titles only and sets all URLs
to null. Record tags, status labels, descriptions, IDs and API/report payloads
are not exported. Pending or ambiguous cards have null title text. Ideas are
always explicitly deferred: the existing local bulk attestation has no
approval or expiry timestamps and cannot satisfy the v3 receiving policy.

The caller supplies independently trusted observation evidence and a separately
curated receiving policy; the function does **not** create either, open private
files, contact Notion, render or publish. Observation is exactly
`{status, attempted_at, observed_at, freshness}` with the v3 section semantics;
old source timestamps must be retained for failed attempts and freshness must
be unknown, stale or missing, never inferred fresh. Every available v2 and To Do
title must match its exact positional UTF-8 SHA-256 entry in the independently
supplied policy; unused entries fail. Ideas bulk approval must be null and URL
bindings empty. Digests do not prove safety, human review or source provenance.
The harness receiver remains responsible for escaping, validation and atomic
publication.

The older reviewed inventory has no reliable latest-attempt timestamp and may
survive a failed later run; it is not the source for this handoff. Never infer
a timed Ideas grant from its old untimed approval. No real content has been
used in the projection tests.

`todo_policy` is a separate offline helper for constructing To Do text
bindings: it requires an independently supplied, validated approval store and
mapping revision, matches each complete sanitized card and ID to its
attestation, and retains separately supplied local-field bindings. It omits
URLs and Ideas. It does not authenticate its arguments, load protected files,
prove a card is still current in Notion, supply attempt evidence, or publish.
Calling it on a stale inventory cannot establish the latest attempt succeeded.
The chosen Ideas renewal period is 90 elapsed days (90 × 24 hours).
The receiving contract allows at most 90 days, including exactly 90 days but
not 90 days plus a microsecond. The existing bulk attestation has neither a
timestamp nor an expiry; do not treat it as a timed grant or backdate one.
The original `project` function continues to defer Ideas; the separate
`project_with_current_ideas` function requires verified timed confirmation.

### Saved local snapshot v4

`scripts/notion_snapshot_export.py` is an offline-only export of the existing
sanitized inventory. It reads the saved inventory, protected alias map and
approval file, but does not read a token, contact Notion, prompt for consent or
write to the repository. It validates each cached item's exact sanitized
content hash and current mapping revision before emitting its title. To Do
items without a matching approval are omitted; the section stays `partial`.
Ideas include only groups whose exact content hash and mapping still match an
existing explicit bulk attestation. Individually approved-only, changed or
unverified groups are omitted; Ideas are `partial` when any bulk-approved
groups remain and `deferred` when none do or the saved inventory did not read
Ideas.

The v4 payload has `observed_at: null` and `freshness: "unknown"` for both
Notion sections. Its `partial` status means saved content is available, not
that the source is current. The dashboard health remains pending/unknown with
null attempt and last-success times. Payloads contain approved titles only:
no Notion IDs, URLs, descriptions, record tags or block bodies. Local Personal
text is withheld in this export; Team records are never read. The separate
receiver policy binds exact displayed text and must remain inline in the
private manifest. The ordinary dashboard, brief and v3 timed-read path do not
accept this snapshot mode; it is for the harness's explicit v4 snapshot-only
receiver. This does not grant, renew or imply permission for a future Notion
read; timed reads still use the separate 90-day consent flow.

Run `python scripts/notion_snapshot_export.py` from the repository root to
create a new ACL-protected output folder under
`%LOCALAPPDATA%\\PersonalAssistantPrivate\\`. The command prints only counts,
statuses and the redacted folder pattern. Keep its payload, policy, manifest
and any rendered dashboard/brief inside that private folder. The manifest's
`generated_at` is export time only and is not a source observation time.

For an explicitly requested, noninteractive To Do refresh, add
`--refresh-notion` and provide `NOTION_TOKEN` only in the process environment.
No token is stored or printed. Missing authentication or a failed read produces
the saved view and a fixed content-free `notion_refresh` status; a successful
read checks each complete source and proposed item against its existing
approval and mapping, leaving changed or new items pending. The refresh reads
only To Do schema and open-card properties, never card bodies or other pages.
It does not read Ideas: old Ideas remain a saved, untimed snapshot, while
future Ideas reads still require an unexpired 90-day grant. The existing v4
snapshot receiver continues to show unknown observation, even after a To Do
read; `refresh-status.json` separately records a real To Do observation time
only after a successful read. This is not a fresh-v3 bridge input.

Each protected output folder also contains `saved-inventory.json`, containing
only sanitized exact-approved content and pending placeholders, with card
descriptions removed. To carry that view into a later export, pass its absolute
path via `--inventory`; the file must pass the protected local-file checks.
The prior inventory and rendered view are never overwritten by a failed read.
The independent harness must select and validate the matching receiver policy;
the export command is not itself a complete dashboard launcher.

For harness integration, `python scripts\notion_suite_adapter.py --no-ai
--inventory <absolute-protected-saved-inventory> --presentation-config
<absolute-producer-policy>` is a separate opt-in operational wrapper. The
producer policy is exactly `{"schema_version":1,"view_model_version":4}`.
The harness must supply `AC_HARNESS_PRESENTATION_PATH` together with the policy;
the destination must be a new private file outside this repository. An
explicit existing protected inventory is required even without presentation;
there is no fallback to the repository cache.

The wrapper requires the harness's noninteractive, disabled-AI,
attempt, result and ready-marker environment variables and waits for the
marker before collection or state creation. It imports the harness's existing
`runner`, `contracts` and `store` APIs; the selected `ac_harness` package must
be available to that process. On entry it removes `NOTION_TOKEN` from its own
environment and passes the value in memory to the Notion reader only; blank
tokens produce `auth_required` when inventory is configured, without looking
for another credential. The result is a bounded, atomic, content-free
suite envelope. On a successful read, the paired sidecar wraps the protected
v4 projection as `schema_version`, `source`, `suite_run_id` and `payload`,
with the same run ID as the operational result. The operational To Do check
records the actual read time; both v4 Notion sections remain saved-only with
unknown freshness. Ideas are never read. The receiver must independently
retain and validate its existing exact-text display policy; producer output
does not grant new display approvals. Authentication, missing inventory and
collection failures produce no sidecar or fresh observation. The standalone
exporter remains separately available.

`notion_timed_ideas.py` handles a 90-day read grant issued at explicit local
consent before reading, followed by separate item confirmation. Its
second-read projection requires source and sanitized hashes and mapping to
match the previously confirmed items, and checks that observation and attempt
are within the pre-read grant window.
Its `confirm_current` and `verify_current` helpers also allow an explicit new
bulk review of changed or new Ideas: the confirmation binds the full current
item hashes and mapping revision, and the second read must match exactly.
They do not themselves establish a trusted execution or persistence boundary.
`two_read_current` sequences consent, caller-supplied durable grant storage,
the first read, local confirmation, caller-supplied durable confirmation
storage and the verified second read. Its storage callbacks must be provided
by a trusted protected boundary.
`overview_notion.project_with_current_ideas` can combine that verified read
with the separate trusted To Do policy in memory. Neither helper publishes a
bundle or establishes that its arguments or persistence callbacks are trusted.
`notion_attempt_journal.py` holds an exclusive lock on an
already-existing ACL-verified private file and records running, successful or
failed attempts and a last-success inventory digest. An interrupted or damaged
journal is not success. It does not run imports or replace inventories.
The older in-place journal is not used by the handoff.

`scripts/notion_private_bundle.py` is a separate Windows-only experimental
publisher/resolver for an already existing user-owned, user-only protected
directory outside repositories. With its exclusive lock held, it verifies the
root, creates explicitly protected per-run files, flushes and checks them, and
atomically replaces a protected state manifest only after both artifacts are
present. Its resolver checks the manifest, exact paths, ACLs, reparse points,
sizes and digests before returning either pair. A failed or interrupted run
retains the previous committed pair; a durable `running` record indicates an
uncertain interruption and can be marked interrupted. Failed writes may leave
unreferenced private staging files. `MoveFileExW` is requested with
write-through and file contents are flushed; this does not guarantee storage
hardware durability across power loss. The bundle helper does not validate
payload or policy semantics or establish human approval.

`scripts/notion_overview_handoff.py` connects the importer, protected attempt,
timed Ideas review and v3 projection into a private bundle. It creates a
consumer manifest and separate receiver-policy file before any harness run;
it neither renders a dashboard nor changes Notion. The full local command and
limitations are in [notion-probe.md](notion-probe.md#private-overview-handoff).
The harness receiver and release/cutover remain separate gates.
