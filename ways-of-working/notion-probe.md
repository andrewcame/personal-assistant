# Read-only Notion metadata probe

`scripts/notion_probe.py` is a standalone manual access check, not a sync or import.
It reads the two approved page objects and the To Do data source documented in
`context/notion-boards.md`. It reports page IDs, the data-source ID, its parent
database ID and property names, IDs and types. It does not read page bodies,
query records, follow relations or write to Notion. Ideas is documented as a
free-form page, so no Ideas database is assumed or discovered.

The probe uses Notion API version `2026-12-01`. On 2026-12-16, the user's
probe succeeded for both page IDs and the documented To Do data-source ID,
including its parent database ID and property schema. This verified metadata
access only. The user subsequently ran the metadata-only query and reported
13 active cards; content access remains unverified.
The probe does not enumerate child blocks, discover databases or check whether
the documented data source is actually embedded on the To Do page.

## Local handoff (Windows PowerShell)

In the terminal running the probe, from this worktree:

```powershell
$secure = Read-Host "Notion integration token" -AsSecureString
$env:NOTION_TOKEN = [System.Net.NetworkCredential]::new('', $secure).Password
try { python scripts\notion_probe.py } finally {
    Remove-Item Env:\NOTION_TOKEN -ErrorAction SilentlyContinue
    $secure = $null
}
```

Enter the token at the hidden prompt, never in chat or a file. The environment
variable exists only in that PowerShell process and its child process; the
command removes it afterwards. Closing the terminal also clears its environment.
Do not use a repository `.env` file or paste credentials into a command or chat.
Review the metadata output before sharing it: schema names and IDs may be private.

Exit code `0` means all three metadata reads succeeded, `1` means one or more
failed, and `2` means no token was supplied. Failures report an HTTP status or
a safe diagnostic, not response bodies. A 403 or 404 can mean that access was
not granted, or that the documented ID is not a public API data-source ID;
do not infer which without further investigation.

Offline tests: `python -m unittest discover -s evals -p test_notion_probe.py`.

## Metadata-only dry-run

`scripts/notion_dry_run.py` is a separate, read-only inventory. It queries only
the documented To Do data source, explicitly requesting Status, Priority and
Record (multi-select) properties, not the Name/title, formula or relation. It
records page IDs and those three properties' option IDs only, without option
names or automatic mappings.
Option IDs are non-empty opaque strings of at most 1,024 characters, preserved
as returned; page and source IDs are validated separately as UUIDs.
Only active, non-trashed pages are queried; the inventory is not a full import.
It does not read Ideas blocks because doing so would retrieve unreviewed text.
Ideas therefore remains explicitly marked as not read, not as empty.

The inventory is written atomically to the git-ignored
`reports/notion-import-dry-run.json`, separate from the dashboard snapshot.
It contains no task or idea text and does not change Notion, the dashboard,
roadmaps or mappings. The user provisionally approved local review of each new
or changed item, to be adapted after trying it.
An incomplete, capped or malformed response fails without publishing a new
inventory; an older file, if present, is not evidence that the latest run succeeded.

After confirming you want the metadata-only query, use the same hidden token
prompt above but substitute `python scripts\notion_dry_run.py` for the probe
command. The token must remain in the same PowerShell process as the command.
Console output shows only a count and gate status, not IDs or content. No
`.env` file is read.

Offline tests: `python -m unittest discover -s evals -p test_notion_dry_run.py`.

## Private alias-map component

`scripts/notion_alias_map.py` provides a Windows-only library, not a command or
Notion integration. It accepts an explicit absolute path to a private JSON file
outside any Git repository and a caller-supplied set of valid aliases. It checks
the opened file's final path, hard-link count, owner and protected Windows ACL;
it rejects inherited or non-user access entries. It never writes the map, prints
its content, reads Notion or approves output. Errors contain no names or paths.

The map uses the format below; the values are fictional placeholders. Each
alias must already be in `context/people.md`. Do not add a real name there.
An entry with a blank or whitespace-only name is an unconfigured placeholder:
it does not match or establish that any text is safe. Its alias must still be
valid. Filling it changes the mapping revision and requires items to be
reviewed again. An entirely blank map is allowed, but detects no names.

```json
{"schema_version": 1, "mappings": [{"name": "Fictional Example", "alias": "AC"}]}
```

The helper normalizes text and mapped names using Unicode NFKC, then replaces
case-insensitive whole-word matches. Duplicate normalized names are rejected;
overlapping matches for the same alias are replaced together, while overlaps
between different aliases return no proposal. Every proposal requires human review:
the helper cannot detect unknown names, sensitive material or every spelling
and does not prevent unreviewed output from being misused by another caller.
The component itself stores no approved text and performs no scheduled processing.

To prepare a map on Windows when the review workflow is ready, create a new
local folder outside every repository, restrict it and its empty map file to
your own Windows account **before** entering names. For example, in PowerShell:

```powershell
$dir = Join-Path $env:LOCALAPPDATA 'PersonalAssistantPrivate'
if (Test-Path -LiteralPath $dir) { throw 'Choose a new private folder' }
New-Item -ItemType Directory -Path $dir | Out-Null
$sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
& icacls $dir /inheritance:r /grant:r "*${sid}:(OI)(CI)F"
if ($LASTEXITCODE -ne 0) { throw 'Could not restrict folder access' }
& icacls $dir /setowner "*$sid"
if ($LASTEXITCODE -ne 0) { throw 'Could not set folder owner' }
$map = Join-Path $dir 'alias-map.json'
New-Item -ItemType File -Path $map | Out-Null
& icacls $map /inheritance:r /grant:r "*${sid}:F"
if ($LASTEXITCODE -ne 0) { throw 'Could not restrict map access' }
& icacls $map /setowner "*$sid"
if ($LASTEXITCODE -ne 0) { throw 'Could not set map owner' }
notepad.exe $map
```

Enter the JSON and names only in the local editor, not in shell commands or
chat. Avoid synced/cloud folders, editor backups and shell transcription.
Do not share the map, path or proposed raw content. The helper verifies access
when loading, but cannot distinguish other processes running as your account;
Windows administrators and the OS remain outside this protection boundary.

The user confirmed that `IN PROGRESS`, `BLOCKED` and `WAITING` are Record
multi-select tags: `IN PROGRESS` means work has started and needs no chase;
`BLOCKED` and `WAITING` have reasons in the card description. This component
does not interpret those tags or read descriptions.

Offline tests: `python -m unittest discover -s evals -p test_notion_alias_map.py`.

### Experimental local review prototype

`scripts/notion_local_review.py` is an opt-in standalone prototype. It has no
Notion access, scheduler or publication path. In an attached local Windows
console it accepts a manually entered item ID and one line of source text,
shows the original and the alias-substituted proposal locally, then requires
the reviewer to type `APPROVE` after checking for names and prohibited or
sensitive material. Ambiguous replacements cannot be approved. The map is
not a detector for unknown names or sensitive content.

The separate approval file must already exist outside a Git repository, owned
by the current Windows user with the same user-only protected ACL as the map.
It stores the item ID/type, digests of the exact source, proposed text and
normalized mapping, and an explicit local-review attestation; it never stores
the original or proposed text. A protected, user-controlled file and explicit
attestation are the trust boundary, not the digest alone. Other programs
running under the same Windows account can alter this file; it does not prove a
human's identity against them. Do not copy approval files into a repository.

Verification reloads the private alias map and rejects changed IDs, source,
proposal or mapping. Since the prototype does not read Notion, it cannot
establish that manually supplied text is the current Notion content; a future
integration must check current content before using an approval. A damaged or
interrupted approval-file write fails closed and may require review again.
The separate import below consumes approvals; no dashboard publication or
status reconciliation is performed.

To try the prototype with fictional data, make a **new empty** approval file in
the private directory created above, apply the same file ACL and owner commands
as for the map, then start `python scripts\notion_local_review.py` in a local
console. Enter both paths at its prompts; don't place names or content in shell
commands or chat. Avoid console transcription, terminal recording and editor
backups. Do not reuse the map as the approval file.

Offline tests: `python -m unittest discover -s evals -p test_notion_local_review.py`.

## Review-gated read-only import

`scripts/notion_content_import.py` reads **open To Do tasks only by default**.
Unless Ideas are explicitly requested, no Ideas request is made, and the
inventory reports `ideas_status: not_read_deferred`, not an empty imported board.
The import first retrieves the approved data source's Status schema and uses
option IDs in Notion's `To-do` and `In progress` groups as open, excluding
options in its `Complete` group. It does not guess from option labels such as
"Done". Missing, unrecognized or ambiguous groups, or cards with unclassified
statuses, fail closed without publishing a new inventory.
It filters the query to open options, validates returned status IDs, follows
pagination, and reads a card's own description only when its `Record` tags
include `BLOCKED` or `WAITING`. It never follows linked pages, reads the
To-Do Completion database, modifies Notion, reconciles status or publishes a
dashboard. Unsupported block types, incomplete results and malformed responses
fail closed. `IN PROGRESS` is a Record tag meaning work has started; this
import does not generate chases.

Each open card and flagged description is reviewed separately in the
local console. Original text is never persisted; only the approved,
alias-substituted proposal can be saved. Check carefully for unfamiliar names and all
prohibited or sensitive material: the map cannot detect them. Type `APPROVE`
only when the entire proposed item is safe; any other response leaves it
pending. Overlapping matches for different aliases are marked ambiguous and need a map fix.
Empty flagged descriptions are marked missing, not approved. Review and
approval apply to the exact returned content, edit timestamps, item and map revision;
changed content, timestamps or mappings require another review. The item IDs remain identities;
titles are display text.

Existing approvals are retained and reused when the exact item and mapping
still match; narrowing this trial does not clear the approval file. If a prior
interactive run was stopped, completed approvals can be reused and unfinished
items still need review. Do not recreate or empty the private approval file.

The script writes approved sanitized content and ID-only pending placeholders
to git-ignored `reports/notion-reviewed-import.json`, not the dashboard's
`notion-snapshot.json`. A complete result means all returned items were
approved, not that Notion was unchanged during the run. Pending, ambiguous or
missing items give `partial_review_pending` and exit code 3; errors exit 1
without publishing a new inventory. A previous inventory may still exist after
an error. A non-interactive run reads the same sources and uses only existing
fresh approvals; it never creates approvals.

Before trying the provisional review, prepare the private map as above, then
create a **separate new empty approval file** in that same private directory:

```powershell
$approval = Join-Path $dir 'approval.json'
if (Test-Path -LiteralPath $approval) { throw 'Approval file already exists' }
New-Item -ItemType File -Path $approval | Out-Null
& icacls $approval /inheritance:r /grant:r "*${sid}:F"
if ($LASTEXITCODE -ne 0) { throw 'Could not restrict approval file access' }
& icacls $approval /setowner "*$sid"
if ($LASTEXITCODE -ne 0) { throw 'Could not set approval file owner' }
```

In the local PowerShell window, from this worktree:

```powershell
$dir = Join-Path $env:LOCALAPPDATA 'PersonalAssistantPrivate'
$env:NOTION_ALIAS_MAP = Join-Path $dir 'alias-map.json'
$env:NOTION_APPROVAL_FILE = Join-Path $dir 'approval.json'
$secure = Read-Host "Notion integration token" -AsSecureString
$env:NOTION_TOKEN = [System.Net.NetworkCredential]::new('', $secure).Password
try { python -B scripts\notion_content_import.py --review } finally {
    Remove-Item Env:\NOTION_TOKEN, Env:\NOTION_ALIAS_MAP, Env:\NOTION_APPROVAL_FILE -ErrorAction SilentlyContinue
    $secure = $null
}
```

Review only on the local console; don't paste names, paths, source content or
the token into chat. Only the final count and status need to be shared. Omit
`--review` for a non-interactive read using existing approvals. The terminal
must not be transcribed or recorded while reviewing.

### One-off approval of current Ideas

The user has reviewed names in Notion, but that alone does not establish that
Ideas contain no other sensitive or prohibited people-process details. To
import the current Ideas, use the same local setup and hidden-token prompt
above, with the **existing** map and approval file, substituting:

```powershell
python -B scripts\notion_content_import.py --approve-current-ideas
```

In the private, unrecorded console, inspect the displayed originals and
proposals. Only if **all current Ideas and displayed proposals** are safe to
save, contain no real names or prohibited people-process details, and contain
no other sensitive material, type `APPROVE CURRENT IDEAS`. Any other answer
leaves new or changed Ideas pending. The tool records a distinct bulk
attestation, not individual review; ambiguous aliases abort bulk approval.
It preserves existing valid open-card approvals without prompting. This is
approval of the exact retrieved content, IDs, edit timestamps and current
mapping, not a standing approval. Notion may change during the run, so the
snapshot is not a transactional view of the board.

For later runs, use `--include-ideas` to read Ideas using existing approvals;
new, changed, or remapped items remain pending. Add `--review` to review
pending items individually. The default without either Ideas option again
reports Ideas as not read. Reusing the bulk flag is a new, explicit local
attestation, never automatic approval. No option changes Notion or publishes
a dashboard.

Offline tests: `python -m unittest discover -s evals -p test_notion_content_import.py`.

## Private Overview handoff

`scripts/notion_overview_handoff.py` prepares a private Overview v3 bundle;
it does not render a dashboard, write to Notion or change a schedule. It uses
the existing protected `%LOCALAPPDATA%\PersonalAssistantPrivate` folder, map
and approval file above. The new `overview-bundles` subfolder and its files
are created with protected user-only ACLs. The folder must be local and outside
all Git repositories. Do not copy its contents to a repository or share them.

In a local PowerShell window, from this worktree:

```powershell
$dir = Join-Path $env:LOCALAPPDATA 'PersonalAssistantPrivate'
$env:NOTION_ALIAS_MAP = Join-Path $dir 'alias-map.json'
$env:NOTION_APPROVAL_FILE = Join-Path $dir 'approval.json'
$secure = Read-Host "Notion integration token" -AsSecureString
$env:NOTION_TOKEN = [System.Net.NetworkCredential]::new('', $secure).Password
try { python -B scripts\notion_overview_handoff.py --review --ideas } finally {
    Remove-Item Env:\NOTION_TOKEN, Env:\NOTION_ALIAS_MAP, Env:\NOTION_APPROVAL_FILE -ErrorAction SilentlyContinue
    $secure = $null
}
```

`--review` prompts locally only for open cards without a matching approval.
Without it, such cards are withheld. `--ideas` opts into reading Ideas: when
needed, type `READ IDEAS` to grant a 90-day read window, inspect all sanitized
proposals on the private console, and type `APPROVE CURRENT IDEAS` only when
they are safe to save. This is a bulk attestation, not individual review;
unknown names, sensitive content and prohibited people-process details are
not automatically detected. A second read must match the exact reviewed
content and mapping before export. An unchanged prior approval is reused
only while its timed grant is valid; new, changed or remapped Ideas require
a fresh local confirmation. An expired grant requires a new `READ IDEAS`
consent. Without `--ideas`, Ideas are not read and are shown as deferred.

Each run records its state before making requests. Successful output prints
the private payload, receiver-policy and dashboard-manifest paths. The
manifest is prepared for the harness `from_manifest` API; the standalone
receiver-policy JSON contains the separate policy for a future bridge. The
handoff does not invoke either consumer. A failed or interrupted run retains
the prior bundle but does **not** make it current: do not render or reuse its
manifest as if the failed run succeeded. Previous HTML is not deleted or
revoked. Local plan, Upcoming and signal text is withheld until a separate
trusted local review mechanism is connected.

On failure, the command prints one content-free line such as
`HANDOFF_DIAGNOSTIC stage=todo-schema reason=authentication`. Only the fixed
stage and reason codes are included; do not share any other terminal output.
The stage identifies the boundary reached (including `private-root`, `lock`,
`map`, `approval`, `todo-schema` and `todo-fetch`); the reason is one of
`missing-config`, `unsafe-permissions`, `malformed-map`, `invalid-approval`,
`review-required`, `authentication`, `http-status`, `connection`,
`invalid-source`, `invalid-response`, `storage-error`, `lock-busy`,
`interrupted` or `configuration-error`. This diagnostic narrows the failure but does not include
the underlying error, URL, path, source ID, response or record content.

The harness receiver remains a separate release/cutover gate; use the manifest
only with a compatible released/pinned harness. Its static API is
`from_manifest(absolute_manifest_path, output=absolute_html_path)` followed by
`publish(document, absolute_html_path, now=aware_clock)`. The output path must
not overwrite an input, and the HTML is private. The 90-day window must still
be valid when the receiver renders; the receiver can reject an expired bundle.

Offline checks: `python -m unittest discover -s evals -p test_notion*.py`.
