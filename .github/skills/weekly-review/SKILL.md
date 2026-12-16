---
name: weekly-review
description: "Run the end-of-week review: what moved, what went stale, which wins still need logging, and what the focus should be next week; then refresh state/now.md. Use when: weekly review, Friday review, what happened this week, review my week, update now.md, plan next week."
---

# Weekly Review

A short, repeatable end-of-week pass that keeps `state/now.md` honest and catches evidence before it's forgotten. Aim for something that takes the user five minutes to read and confirm.

## Inputs

1. `state/now.md` — last week's decisions and Upcoming items
2. `context/role-brief.md` — grounding (open full sources only if needed)
3. `python scripts/check.py stale 7` and `python scripts/check.py validate` — if you cannot run commands, ask the user to run them and paste the output, or read front-matter `updated:` dates directly
4. What changed this week: `git log --since="7 days ago" --name-only` if available; otherwise records whose `updated:` falls in the last 7 days
5. `context/my-role/horizons.md` — the Now list

## Method

1. **Moved** — list records updated this week and what changed, in one line each.
2. **Last week's focus** — the dashboard's Focus is Notion To Do cards, so judge done / progressed / not touched from the Notion snapshot (cards now Done), `python scripts/report.py --tasks`, and the roadmaps. Don't infer progress that isn't recorded; ask.
3. **Wins to log** — spot outcomes that look like achievements (for AC) or team evidence (for a team member) but have no entry, including challenges and improvements that closed this week without `outcome:`. Ask the user to confirm each one before handing it to Capture. Never write an achievement or evidence from inference alone.
4. **Stale Now items** — any Now record not updated in 7+ days: ask whether it is genuinely active. If it explicitly has no current action, report that rather than treating a missing card as stale work or proposing a replacement task; propose a horizon change only for AC to decide. Then list the WAITING and BLOCKED cards from `python scripts/report.py --week` with their reason and days since edit, and flag any past the chase (WAITING, 7+ days) or escalate (BLOCKED, 3+ days) threshold.
5. **Next week** — propose up to three focus items, anchored on the Now horizon. If leadership direction or a stuck challenge argues for something else, say why.
6. **Housekeeping** — list any `validate` errors, and anything flagged by `stale` that isn't in Now (one line each, no essay).

## Output

- **Moved this week** · **Last week's focus: outcome** · **Wins to log (confirm?)** · **Stale Now items** · **Proposed focus for next week** · **Housekeeping**
- Then a proposed new `state/now.md`, shown in full. After the user confirms and checks pass, run `python scripts/report.py` and `python scripts/people_report.py` to refresh both dashboards (see [dashboards.md](../../../ways-of-working/dashboards.md)); never open their output.

## Writing Rules

- Only write `state/now.md` after the user confirms. Exception: Done reconciliation (notion-sync Flow 6) applies directly when AC has moved a card to Done. Set **Updated:** to today. `state/now.md` holds only **Upcoming** (read by the dashboard: one point per bullet, starting with the related record, e.g. `IMP-08 Short label — the point`, or `General — …`) and **Recent Decisions**. Focus comes from Notion To Do cards and roadmap owners, so make next week's focus real by creating To Do cards (tagged with the record) rather than free text.
- Keep `state/now.md` to one screen: drop past Upcoming items and move decisions older than ~4 weeks out (they live in their records), and keep "Recent Decisions" to the last five.
- Achievements, evidence, challenge updates, and status changes go through Capture (or the Capture rules) — not this skill.
- Aliases only. The user may speak candidly about people; use it as context, but anything written to `state/now.md` or handed to Capture follows the [people-records standard](../../../team/README.md#writing-standard) — say what was left out.
