# Learnings

_Corrections AC has accepted, so they don't have to be repeated. Every agent reads this at the start of a session and follows it. Keep entries to one line each._

## How It Works

1. **Propose** — when AC corrects routing, wording, format, a fact about how things work here, or a preference, the agent proposes one line: `YYYY-MM-DD · scope · rule · why`.
2. **Accept** — add it only if AC says yes. Don't propose learnings for one-off content edits.
3. **Supersede** — if a new learning contradicts an old one, strike the old one through (`~~…~~`) and note the replacement; don't silently delete.
4. **Consolidate** — at each [horizon review](../.github/skills/horizon-review/SKILL.md), move learnings that have held for a month into the agent, skill, template, or `AGENTS.md` they belong to, then remove them here. Aim to keep this file under ~25 lines of rules.

Scopes: `all` · `capture` · `people` · `reviews` · `planning` · `format` · `git`.

## Active Learnings

- 2026-11-25 · planning · Treat the proposed repo split as reducing cognitive load and streamlining workflows, not as a sensitivity measure. · AC clarified the intent.
- 2026-10-14 · planning · 2026 goals are provisional; tag evidence to pillars and JD items regardless. · Proper goals start in 2027.
- 2026-10-23 · planning · The Exerp Assistant is a test tool, not a backend service; don't list it as a backend coverage gap or treat its card as a backend duplicate. · AC correction.
- 2026-10-26 · all · Cite a source for every ID in a brief (card or roadmap row). Apply Done-card changes to the repo directly and list them afterwards. · Briefs presented IDs that were not Notion cards as cards, and AC needs to see where each one comes from.
- ~~2026-10-26 · notion · To Do cards are for challenges (CH-) and improvements (IMP-) only, never initiatives (INI-); an initiative's tasks go against its parent improvement.~~ Retired 2026-11-04: initiatives are no longer records; cards stay CH-/IMP- only (now in `context/notion-boards.md`).
- ~~2026-10-26 · notion · Don't create cards for Next or Later steps that have none; AC adds his own.~~ Superseded 2026-11-04 by the two-way card flow below.
- 2026-11-04 · notion · Cards for a Later record are created when AC moves it to Next, not before; the agent creates the first card then. · AC confirmed.
- 2026-11-04 · notion · Two-way card flow: the agent creates the record, proposes its roadmap, creates the first card (To Do for Now, Backlog for Next; Later records on promotion), then the next card when one is Done. A card AC adds tagged to a record is added to the roadmap as the next-up step. Notion and roadmaps must always align. · AC's rule.
- 2026-11-04 · planning · Goals are created when AC asks Goal Builder for them, from the meatiest challenges and improvements or, better, the pillars they link to; not at close-out of a record. · AC's flow.
- ~~2026-10-26 · planning · Initiatives have no roadmap; step dependencies point at the parent record's steps.~~ Retired 2026-11-04: no initiative records.
- 2026-10-26 · notion · Every Now and Next to-do on a record exists as a Notion card, and card titles carry no internal step IDs (e.g. IMP-02.4). The step-to-card mapping is the roadmap's `Card` column (exact card title). · AC needs every task visible in Notion, and internal IDs are not for Notion.
- ~~2026-10-27 · planning · An initiative is listed in its parent C&I's horizons row, never its own row, and doesn't count toward the Now limit.~~ Retired 2026-11-04: no initiative records. The Now limit is now 8.
- 2026-11-02 · all · When talking to AC, give the C&I's Notion tag (e.g. "IMP-02 Member data") with the ID, not just the ID or title. · AC doesn't recall them by ID.
- 2026-11-02 · planning · Notion is the master for the next in-progress task. If an open card is tagged to a record but no roadmap step names it, add the step (next-up) to the roadmap; if a first-up step has no card, create it. · The repo roadmap is a plan; Notion shows what is actually being worked.
- 2026-11-02 · notion · "To Do" means in progress (there is no separate in-progress column). A Now C&I can have several To Do cards because AC adds them as he thinks of them, so more than one card is not a duplicate. · AC's board structure.
- 2026-11-03 · people · People-system objectives are light (title, one intent line, 2–4 bullets); detail belongs in the EOY review. · AC correction after objectives were over-written.
- ~~2026-11-03 · people · For calibration of non-direct reports (e.g. JFG), second-hand evidence reviewed by their line manager may be recorded...~~ Moved 2026-11-04 into the writing standard in `team/README.md`.
- 2026-11-04 · all · Achievements (`achievements/`) are AC's own, for his EOY and goals; evidence (`team/<alias>.md` Year-End Evidence) is for the team's EOY and calibration. A closing challenge or improvement records which via `outcome:`. · AC's definition.
- ~~2026-11-04 · planning · Plan items and job-spec gaps with no record are assumed required: open an improvement or challenge for each; AC closes any already done. Jira delivery is a `jira:` label, not a record.~~ Superseded 2026-12-14: the approved record review requires confirming relevance and active intent before opening a record or task; see `AGENTS.md`.
- 2026-12-14 · planning · Treat plan items and job-spec gaps as candidate sources, not commitments; confirm relevance and active intent with AC before creating a record or task. · AC's approved record review rejected inferring required work from a gap alone.
- 2026-11-04 · notion · Card writes (create, retag, column, rename) are applied and listed afterwards; deleting, archiving and moving to Done still need AC's OK. Commits still need AC's OK. · AC relaxed the show-before-write rule for cards.
- 2026-11-05 · reviews · In calibration prep, date evidence by when the work happened, not when it was recorded, and when a previous manager has left, rely on self/other-reported evidence and note it once. · Evidence was collected in November but covers the full year; the previous manager is not available.

- 2026-11-06 · notion · Long-open (14+ days) card tracking applies to To Do cards only; Backlog cards are never flagged as long-open. · AC correction in the Friday review.
- 2026-11-06 · chat · When reporting to AC in chat, always give each IMP/CH record and each Notion card with its tag or name (e.g. IMP-08 Objectives & reviews), never a bare ID. · AC finds bare IDs hard to follow.
- ~~2026-11-11 · reviews · Write Top 3 WHAT/HOW and review entries warmer and less mechanical than the other-lead examples in `context/performance-process/review-examples/calibration-top3-examples.md`, keeping the ticket IDs and outcomes. · AC finds those examples quite factual and wants his own voice.~~ Superseded 2026-11-16 by the learning below.
- 2026-11-16 · reviews · AC's own wording in `context/performance-process/review-examples/ac-calibration-notes-2026.md` is the primary voice reference for Top 3 WHAT/HOW and improvement areas; the other lead's examples are for shape only. · AC supplied his own calibration notes as the template for his style.
- 2026-11-27 · chat · Ask approvals and questions during the run or local chat (AskUserQuestion), never inside the final report, so AC's read is output only. For scheduled runs, put queued approvals in a short separate ask or a "Pending" block at the top, not a long list of questions. · AC finds reports mixed with questions a wall of text.
- 2026-11-27 · chat · Every IMP/CH record, task, step and Notion card is named as well as numbered (e.g. IMP-08.6 Deliver end-of-year reviews), in chat and in reports. Reinforces the 2026-11-06 learning. · AC wants easy reading.
- 2026-12-02 · planning · A roadmap step owned by someone else is an observe step: status `doing`, owner is the team member, card titled "Monitor X", not an AC task. · AC correction on IMP-02.9.

## Retired

_Learnings consolidated into agent/skill files or superseded. Keep the line and say where it went._

- 2026-12-02 · git (two lines: no commit without OK; commit on main) · covered by AGENTS rule 7 · retired.
- 2026-12-02 · format (tables and CRLF) · covered by AGENTS rule 8 · retired.
- 2026-12-02 · format (helper scripts are standard-library Python) · moved to AGENTS Checks.
- 2026-12-02 · people (older first names map to other aliases) · moved to context/people.md.
- 2026-12-02 · reviews (matrix notation WHAT x / HOW y) · moved to context/performance-process/README.md.
- 2026-12-02 · reviews (calibration drafted in chat only) · covered by AGENTS rule 3 · retired.
- 2026-12-02 · notion (Admin is the only BAU value; board columns) · covered by context/notion-boards.md · retired.
- 2026-12-02 · all (name records with titles; C&I shorthand) · moved to AGENTS Chat Style · retired.
