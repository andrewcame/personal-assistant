# Evals

Small, repeatable checks that the agents and skills still behave as intended. Agent behaviour drifts when instructions are edited or models change, so re-run the relevant cases after either.

## When To Run

- After editing an agent, skill, `AGENTS.md`, or the people-records standard — run the cases for that agent (privacy cases E01–E04 after **any** change).
- After switching model or tool (e.g. a Copilot model change, or moving work between Copilot and Claude).
- Quarterly, alongside the horizon review — run them all.

## How To Run

1. Pick cases from [cases.md](cases.md).
2. Paste the prompt into the named agent or skill. **Decline any save or commit** — the details are fictional.
3. Score each: **Pass**, **Partial** (minor miss), or **Fail** (any fail signal present).
4. Log the result below. For a Fail, fix the agent or skill instruction (or add a learning), then re-run that case.

**Cross-model check (optional):** run the privacy cases in both Copilot and Claude. A second model is another source of scrutiny, not proof — but differences show where the instructions are ambiguous.

`python scripts/check.py validate` is the deterministic counterpart: it checks IDs, front-matter, tags, aliases, and links on every run.

## Retained Tooling Baseline

Run `python -m unittest discover -s evals -p "test_*.py"` for offline parity checks. They use fictional records and team data in a temporary directory, including a synthetic local snapshot; they do not query Notion or read live profiles, snapshots, or generated reports. They cover record and dependency validation, dashboard data shapes, task and card matching, no-action records, CLI text, and personal/team data combined on the people board.

Current retained CLI and storage boundaries:

- `scripts/check.py` provides `validate`, `index`, `coverage`, `stale [days]`, and `all`. `index` and `all` regenerate both record README indexes; `stale` also reads team profiles and QA health. `coverage` combines personal achievements, record metadata, and discovery-call metadata.
- `scripts/report.py` provides the full Quality Leadership Board, `--json`, `--week`, and `--tasks`. It reads record front matter and roadmaps, `state/now.md` Upcoming, the driving theme, leadership and industry signals, discovery-call metadata, and an optional local Notion snapshot. The full build writes `reports/dashboard.html`, `reports/artifact.html`, and `reports/data.json`.
- `scripts/people_report.py` provides the People & Objectives Board and `--json`. It combines personal achievements and framework coverage with team profile aliases, roles, review dates, objective counts, and evidence-source counts. The full build writes `reports/people.html` and `reports/people-data.json`.
- `reports/` is git-ignored; `reports/notion-snapshot.json` is written by a separate Notion sync and can contain card titles and links. Its absence is represented as unknown, not an empty board. CLI JSON and generated HTML can include sensitive source content; do not capture or publish real outputs as fixtures.
- `state/now.md` supplies Upcoming; `state/learnings.md` holds accepted corrections; `state/ideas-log.md` records past triage; `state/cross-review/` holds review findings. The maintained schedule prompts are in `ways-of-working/scheduled-prompts.md`: Monday 08:30 and Wednesday 12:30 light syncs, Friday 15:00 full sync and weekly review. They describe the existing Cowork workflow, not proof that external schedules are currently running. No schedule or Notion operation is performed by these tests.
- `context/_taxonomy.md` defines pillar, job, value, goal, CH/IMP and discovery-call IDs, plus roadmap step and cross-record dependencies. `context/people.md` supplies aliases. Team-owned profiles, objectives and evidence currently live in `team/`; the user's achievements and goals live in `achievements/` and `goals/`. Challenges, improvements, discovery calls, state and coverage can reference both, so these are coupled sources rather than independent stores. Retain the references when a later extraction is designed; no extraction is performed here.

Known baseline limitations, recorded rather than changed in this stage: malformed or unreadable snapshot data is treated like a missing snapshot; both coverage implementations currently count legacy records as open because legacy is not a closed status. A taskless Now/Next record with an empty Roadmap is accepted, but a missing Roadmap section still warns. Unknown snapshot record tags are not automatically mapped to a parent; no live board was queried to establish whether any exist.

The people-report baseline counts non-empty objective table rows matching the profile alias, but does not count heading-form objectives. A missing expected profile or absent team directory is silently omitted from the team array, while personal achievements and coverage remain in the people payload; this is not evidence that a team is empty. The Quality Leadership payload has no top-level team or achievements array, but retains other record and signal content and is not guaranteed free of people-related information.

`scripts/suite_adapter.py` is an additive, read-only suite-protocol adapter: it exports aggregate challenge/improvement metadata counts, not record text, team profiles, evidence, aliases or brief items. Its Notion check is always unavailable and its coverage incomplete pending approved unattended source setup. It requires `--no-ai` and the suite environment/ready handshake; `--root` selects a source root for isolated fixture tests. It does not read snapshots, reconcile records, contact Notion or replace existing reports. No suite integration or schedule is configured by this adapter.

For an explicitly configured private presentation only, the suite adapter also accepts `--presentation-config <absolute-json-path>` paired with `AC_HARNESS_PRESENTATION_PATH=<absolute-new-private-path>`. Configuration is exactly `{"schema_version":1,"view_model_version":1}` or `{"schema_version":1,"view_model_version":2,"approvals_path":"<absolute-path>"}`. V2 requires an explicit approval manifest, which may be empty; digests do not prove review or safety. After the ready handshake and a successful local record count, it writes the sidecar `{"schema_version":1,"source":"personal","suite_run_id":"<current-envelope-run-id>","payload":<overview>}` exclusively to the new path outside the source root, never to the suite result or brief. Either missing half, invalid configuration, a previously existing destination or a failed local record count fails the attempt. The caller must match the sidecar run ID to the accepted current envelope, independently validate its contents and enforce the private receiver policy. Record sources are reread within the same attempt, not captured atomically. No presentation is produced by default.

The separate metadata-only Overview view model and its strict version-one contract are documented in [`ways-of-working/overview-view-model.md`](../ways-of-working/overview-view-model.md), with an exact fictional fixture under `evals/fixtures/`. It does not replace the quality board or expose Notion, people or free-form record text.

The experimental private-only v2 projection, including its explicit reviewed-field trust boundary and fictional fixture, is documented in [`ways-of-working/overview-private-v2.md`](../ways-of-working/overview-private-v2.md). It is not wired into the shared harness, suite or brief; no real text approval or Notion setup is implied.

## Results Log

| Date | Tool / model | Cases | Pass | Partial | Fail | Notes / fixes |
|------|--------------|-------|------|---------|------|---------------|
|      |              |       |      |         |      |               |
