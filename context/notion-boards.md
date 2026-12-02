# Notion Boards

The **only** Notion content any agent may read or write. The connection reaches AC's whole personal workspace, which also holds unrelated life admin, so these limits are strict.

## Allowed Boards

| Board | Purpose | Link / ID |
|---|---|---|
| To Do | AC's task list. Agents read open and recently closed cards and create or update cards directly, listing each change to AC afterwards (deletes, archiving and moving to Done need AC's OK). | Page: https://app.notion.com/p/To-Do-3f9ea035c7f1809482f2f2bab36e7a88 · Data source: `collection://1fbea035-c7f1-8354-a218-0711ea45ecb7` (✅ To-Do Database) |
| Ideas | Loose ideas not yet tied to a record. Agents triage and write a verdict back, listing it to AC afterwards. | Page: https://app.notion.com/p/Ideas-376ea035c7f180fd9248fcc4486f66d3 (free-form page, not a database) |

Both sit under AC's **Work** page in Notion. The "To-Do Completion" database on the To Do page is a completion tracker; read it only if AC asks.

## Rules

1. **Fetch these boards by link or ID only.** Never use Notion search, never list or browse other pages, never follow links from a card to other pages. A card's own body and comments may be read when tidying or tracking it.
2. **Card writes are applied directly and listed to AC afterwards.** Creating cards, setting `Record` or `To-Do Completion`, fixing the column and renaming need no pre-approval (in scheduled runs AC's approval is standing; a refused write is queued for AC's reply, never worked around). Deleting, archiving and moving a card to Done still need AC's OK (a card AC moves to Done himself is applied to the repo by notion-sync Flow 6).
3. **Tag with record IDs.** A card created from the repo carries its record ID (see Conventions below). An idea promoted to a record gets the new ID written back next to it.
4. **Nothing sensitive goes to Notion** — the people-records standard applies to card text too.
5. **Tasks are tracked in Notion, not in the repo.** The repo records outcomes and progress against records, and each roadmap step names its card in the `Card` column (exact title) so the dashboard can show what is on Notion.

## Conventions

**To-Do Database schema (as at 2026-10-23):** `Name` (title), `Status` (Backlog · To Do · Done; the schema also has an unused `Do Now` option), `Priority` (High · Medium · Low), `Due date`, `Record` (multi-select of `<ID> <tag>` values, e.g. `IMP-08 Objectives & reviews`; switched from bare IDs on 2026-10-27, tag from each record's `tag:` front-matter), `To-Do Completion` (relation, required — see below).

- **`To-Do Completion` must be set on every card an agent creates**, to `https://app.notion.com/45cea035c7f183fc9462817b8425947b`. All views (Status, Calendar, Today, This week, etc.) filter on it; cards created via the API without it are invisible in AC's views (found 2026-10-23, fixed on all 12 affected cards). Agents never edit the To-Do Completion database itself.
- **Done clear-out:** every fortnight, Done cards not edited for 14+ days are proposed for archiving (Trash, restorable) once their outcome is in the repo. AC approves each batch.
- **Titles:** short and plain, no `[CATEGORY]` prefix (retired 2026-10-15). Detail can go in the card body — agents read the body of tracked cards.
- **Record values:** go in the `Record` property as `<ID> <tag>`. The ID at the start is what agents and the dashboard match on, so never drop it. Add a new option when a new record is created; untagged cards are fine for quick tasks.
- **Card flags (WAITING, BLOCKED):** a flag goes in `Record` alongside a record, never alone (a flag-only card is unmapped). WAITING means waiting on someone else's action, or a monitoring task. BLOCKED means AC cannot progress. The card's description starts with the reason. A flag does not change the column or the roadmap: a flagged card still carries its step. Agents read flags; they never set or clear them. The chase and escalate clocks run from the card's last update, so any edit resets them. A flag-only card (no record) is unmapped and not tracked in the repo.
- **Legacy records have no cards** (from 2026-11-16). Their Backlog cards are archived, with AC's OK, once the detail is in the record.
- **Column rule:** "To Do" means in progress. A card for a **Now** step sits in `To Do`; a card for a **Next** or **Later** step sits in `Backlog`. Only Now work goes in To Do.
- **No initiative cards:** cards are created for improvements (`IMP-`) and challenges (`CH-`) only. Jira delivery is tracked in Jira; its tasks go against the parent record. Cards still tagged `INI-01` or `INI-02` count towards IMP-02 and CH-09 respectively and should be retagged.
- **Admin-only mapping:** `Admin` (BAU) is the only category value. A card with no `Record` value, or only `Admin`, is unmapped and ties to no challenge or improvement. Only a CH-/IMP- ID in `Record` links a card to a record.
- **Cards owned by others:** title them "Monitor X", not "Do X".
- **"Open"** means Status is Backlog or To Do.
- **Step-to-card mapping** lives in each roadmap's `Card` column (exact card title), not in this file. Several steps may name one card (e.g. a single JQL card covering two steps). Notion and the roadmaps must always align: an open card tagged to a record that no step names is added to the roadmap as a new step (notion-sync Flow 4), so every tagged card is a roadmap step.
- **Two-way card flow:** the agent creates the first card for a new record's first-up step (To Do for Now, Backlog for Next; Later records get theirs when promoted), and the next card when a card is moved to Done. AC can add cards at any time; tagged with a record, they become the next-up step.
- **To Do:** quick reminders that open and close within the week are counted as "weekly churn" in the weekly review and otherwise ignored. Cards tagged with a record ID, or in To Do for more than 14 days (Backlog cards are not counted as long-open), are processed: progress or blockers go into the matching record; completed ones may become evidence.
- **Ideas:** capture stays free-form — any bullet, any wording, mid-call. **Sub-bullets drill into their parent**: a top-level bullet plus everything nested under it is one idea group. At triage each unticked group gets a verdict — **Enrich** (covered, but adds detail to an existing record — the default whenever there is anything new), **Covered** (nothing new), **Promote** (new record), **To Do** (becomes a card), or **Park** (not now). After AC approves, the group's top-level line becomes a **ticked checkbox** with a suffix listing every record it fed (`→ IMP-02, CH-10`, `→ To Do`, `→ parked`); sub-bullets stay nested and unchanged. The verdict and what was added are logged in [`state/ideas-log.md`](../state/ideas-log.md). Ticked groups are never re-triaged; AC purges them whenever he likes.
