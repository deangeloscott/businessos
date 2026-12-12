# Keeping Knowledge Current

An ongoing watch should leave the organization knowing more, not holding more. New information is folded into what is already known; it is added only when it is genuinely new. This applies to every repeated check: research, competitors, prices, grants, regulations, local search, content, opportunities.

The model judges meaning (relevance, identity, what a source shows, how it relates to current findings). The harness runs and schedules the work. AURA keeps the records consistent: stable identities, statuses, dates, sources checked, links and notifications. AURA never filters meaning with keywords.

## Two layers

- **Things** — the items a watch tracks (papers, grants, competitors, prices, posts, opportunities, people, models). They live in the watch's maintained collection, where they appear, change, expire or are replaced. A thing has one home: another collection shows it by placing `<collection id>/<result id>` in its outline, and a finding mainly about it names it the same way in `subject_refs`, so everything known about it gathers on its page. Works worth reading (landmark papers, books, courses) are things too, with a `why_read` field. See [projects and results](../../docs/projects-and-results.md).
- **Understanding** — what the things add up to: findings such as "method X beats Y on reasoning benchmarks" or "two competitors now offer same-day service". Findings are `Insight` records linked to the collection with `extensions.businessos.collection_refs`. Each has a one-line `title` people and AIs can scan, and a `statement` with the detail. They carry their status and evidence, and they are what future work retrieves. A finding that matters to several collections is linked to each, never copied. Most findings describe the current state; a finding may instead be `basics` (a settled concept or method someone needs first) or an `open_question` (an unresolved question, bet or forecast, with `review_after` for when to see how it turned out), given as its `kind`. Together they cover what was, what is and what is coming.

A grants watch is mostly things; a research watch is mostly understanding; a competitor watch is both. Not every run produces a finding. Do not create findings merely because a run happened.

## Each run

1. **Ask for what is new.** Read the collection first (`workspace_collections.py show`): its purpose, outline, current entries, latest check, findings, related findings elsewhere in its project, when each source was last checked, source setting and dismissed results. Sources not checked for a while come first when a run can't cover them all. Use each source's own filters (category, keyword, date, "posted since", newest first) and the last check date. Start with unread links in the latest check’s `coverage.deferred`, even when they predate that check.
2. **Triage on the cheapest useful signal.** Title, abstract, snippet, opening paragraph, publisher, or who cites it. When an item has no summary, read its opening. Keep borderline items; the full read decides. Dismissed results show what the person does not want. An item skipped wrongly can return when later sources cite it.
3. **Read only what passed, within a budget.** If more items pass than a proportionate run should read, read the most promising and leave the rest for the next run, recording their links in `coverage.deferred`. Carry each link forward until it is read or deliberately dismissed. Send an empty deferred list when all are resolved. A watch should never exhaust the person's plan or context.
4. **Update the things.** Apply the collection with stable identities, real coverage and a reason for each material change. Unchanged checks record coverage only.
5. **Fold into understanding.** Assess changes against relevant prior conclusions and the watch's purpose; accumulated changes or a new organizational need can make earlier evidence important. For each material item:
   - **supports** or **extends** a finding: add an evidence link (`supports` or `extends`) and refresh `reviewed_at`;
   - **challenges** a finding: add a `contradicts` link; mark the finding `contradicted` when the conflict is material and unresolved;
   - **replaces** a finding: save the new finding with `extensions.businessos.supersedes` naming the old one, and mark the old one `superseded` (it stays as history and leaves ordinary retrieval);
   - **adds** a genuinely new finding, after checking the collection's findings and its related findings: when one elsewhere already says it, add the evidence there and link it to this collection instead;
   - **changes nothing** (the most common outcome).

   Status follows the evidence: `candidate` for a single or unverified source, `supported` when inspected evidence supports it, `contradicted` while materially challenged, `stale` when it is due for review and not yet rechecked. Strength comes from visible factors: independent sources (a repost is not a second source), source quality, replication, and conflicts. State them briefly in the finding. Keep the source's claim separate from the conclusion drawn from it, and never state a conclusion more strongly than its evidence. A finding stays as short as its evidence allows; a later check may tighten its wording as well as qualify it.
6. **Set when to look again.** Give each finding `extensions.businessos.review_after` matching how fast the subject moves: weeks for news and prices, months for research. A fact that depends on a future date (a deadline, an expected closing, a launch) is reviewed on that date.
7. **Report only real change.** A run with material changes is surfaced to the person once; a run without them records coverage and stays quiet. A report may also briefly name a related area the person would likely want to follow (a neighbouring idea, a new kind of source, a question the findings raise) as a possible new watch or next thing to learn. Suggest it; never start one without them.

New evidence for a finding is saved with `scripts/persist_research_bundle.py` (sources, observations and insights in one validated write). Changes to an existing finding (status, links, review date, supersession) use `scripts/remember.py` with its `object_ref`. A correction carries its evidence like any other change, and the corrected finding then reads as a plain statement of what is true, for someone reading it fresh; what the old wording got wrong is recorded with that evidence, not in the finding's text. A correction reaches every finding and result that states the fact (`workspace_collections.py context --item <id>` lists those resting on the same sources). When several runs save at once, as a first setup across several topics might, finish with one pass that merges overlapping findings.

## Sources

Keep sources at the collection's `source_copies` setting:

- **`quotes`** (default): a stable link, the citation, and the exact passages that support each part of a finding, with their fingerprint. Quotes are verbatim and as short as checking allows: the sentence with the result, the sentence with the limitation. This is support-grade under [research evidence](research-evidence.md).
- **`full`**: also keep a copy or snapshot of the whole source in the workspace.

Whatever the setting, keep a copy or snapshot when a finding depends on a **fragile** source: one likely to change or disappear. Examples: social posts, forums, personal pages, live coverage, pricing and competitor pages that change by design, and reporting on contested topics or conflict regions where removal or suppression is plausible. Stable sources include versioned papers (arXiv, DOI) and official registries. Save a public archive link (for example the Internet Archive) when one exists, and look for independent sources on contested topics. A source that later disappears is recorded as a fact, never as proof its claim was false. A bare link is a lead, not support. Copies stay private to the workspace.

## Upkeep

Upkeep runs inside the watch's own task when it is due (about monthly, or as the person prefers), not as a second task. Mark it with `"upkeep": true` in that run's collection apply so the next run knows when it last happened. Upkeep looks only at:

- findings past `review_after`, which are rechecked, confirmed, marked `stale` or retired;
- findings challenged since the last upkeep;
- findings that overlap, which are merged with the older one marked `superseded`;
- a few findings rechecked against their saved quotes, favouring those no app but their writer has checked (`made_by` and `checked_by` in `show`): a model reviewing its own kind of writing misses its overreach, so another app's eyes catch the most. Each finding checked gets a fresh `reviewed_at`, and AURA notes who checked it;
- dismissed results, which sharpen triage.

Do not rewrite the watch's purpose without the person; suggest a change in the run's report instead. Nothing is deleted. Evidence that no current finding cites simply stops appearing in current views.

## Keep the pieces connected

- Bind the scheduled task that runs a watch to its collection, so the collection shows what keeps it current and the task shows what it updates: `python scripts/workspace_projects.py bind --business-id <id> --input '{"kind":"task","ident":"<native task id>","collection":"<collection id>"}'`. Put the output of `python scripts/workspace_collections.py instructions --business-id <id> --id <collection id>` in the task's instructions so every run knows its collection and this method. Tasks created through AURA's scheduled-task form get both automatically.
- When a single source deserves its own memory (a particular competitor, regulator or publication), keep it as a `SourceProfile` with `extensions.businessos.collection_refs` naming the watch.
- A collection may keep an **outline**: a short overview and a few sections in reading order, each with a short introduction that explains the basics and the findings and results it holds. It is the collection's readable page, the thing a person learns from and an AI navigates, so it stays current: when a run's findings change what a section teaches, the same apply rewrites that introduction (or the overview) with `"outline"` and a short `"note"` saying why. A section sent without `refs` keeps what it holds. Place new findings and results with `"place"`. Adding, removing or renaming sections is suggested in the run's report. Upkeep is the natural time to check the outline still fits.
- A project can keep the same kind of outline over its collections (`workspace_projects.py edit` with `"outline"`, sections listing collection IDs), so a large area reads as groups in a sensible order.
- A document written for a collection, such as a foundations briefing, is an `Asset` with the collection in its `extensions.businessos.collection_refs`, so it opens from the collection. It is a dated snapshot of what was known then; the outline is what stays current. Its current findings stay in the records rather than copied into it. A run's working files (scripts, downloads, drafts, ledgers) go under the workspace's `runtime/work/`, which **Files** doesn't list; the project folder holds what people read.
- A long run (a new collection's foundation pass, a broad review) saves each part as soon as it is ready rather than everything at the end, so a run cut short by a usage limit or a closed computer keeps what it finished, and the next run continues from what is saved instead of starting over.
- Findings and source memory belong to one organization. Findings read from another workspace are read-only context: cite where they came from and never write or link across workspaces.

## Cadence and cost

A collection says how often it should be checked and why (`"cadence": {"every": "week", "reason": "..."}`, in an apply or configure): daily or weekly for fast-moving topics, monthly for steady ones, quarterly or yearly where little changes. When the pace of change shifts, a burst of releases or a quiet stretch, a run sends a new cadence with the reason; the earlier advice is kept with its dates, and the collection shows when a linked scheduled task runs at a different pace so the person can change it. Prefer the slowest cadence that stays useful. Scheduled work has its own context and costs; retrieve relevant current findings, not whole histories. The host chooses models and tools. Deepen where unresolved questions justify it, without recurring source-count targets.
