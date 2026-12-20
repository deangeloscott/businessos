# Projects and saved results

Projects connect chats, useful files, goals, guidance and native scheduled work. A project can have a folder, but a folder is not its identity. Project IDs survive renaming; workspace-relative folders survive moving the workspace. Linking work never copies its contents into every chat or changes native permissions.

In a project's menu, **Project work** shows its linked work, saved results and discovered files. **Files** has a project filter and **New collection**. Collections keep a current list; dated reports preserve separate installments. Ordinary documents and media keep their existing file/version behavior. Working without a project or an end goal remains supported.

Projects are ordinary portable workspace data in `.businessos/projects.json`. Older project settings migrate on a deliberate write. Workspace backups include the manifest. Removing a project archives its relationships and ungroups its chats, retaining files, collections and native tasks. Restore it in Search → Archive & recovery. External folders and native schedulers remain owned by their original app/device; reconnect their locations after moving to another computer.

Use **Copy for sharing** on a result, or choose **Saved** and copy the matching saved results together. Review and edit the text before copying it to a message. The preview uses current values and web source links. You can optionally include the [weekly client reporting example](examples/weekly-client-report.md) when that method would help the recipient.

Choose **Keep this up to date** on a collection to start a scheduled task with its purpose and result destination filled in. Choose the timing and confirm in the task form. When a task is already linked, use **Open task** to review it.

## Producing useful work

AURA chat processes receive a scoped producer reference. When a native app deliberately creates an Asset through `remember.py`, the existing helper records known project, chat and goal associations. Later edits preserve the saved associations and respect explicit changes or removals. Existing explicit associations win; project membership remains separate from automatic model context. A raw tool file-change event is not proof of a finished deliverable, so AURA does not promote every temporary file into memory.

A watch keeps knowledge current, not just a list: its collection holds the things it tracks, and linked findings hold what they add up to. Each run folds new information into those findings instead of piling up entries; see [keeping knowledge current](../core/policies/keeping-knowledge-current.md).

For repeated research, choose a maintained collection when the user needs current entries. Choose dated reports when each installment is a historical deliverable. Keep native documents, spreadsheets, databases and media in their useful formats; an Asset or project reference can point to them. The local collection helper is optional and requires no running UI, cloud, database service or additional model.

The model determines relevance, source identity, semantic duplication, materiality and what deserves saving. Stable item IDs identify the same grant, job, story or finding across runs. Syndicated copies are not independent corroboration merely because their URLs differ. A hash or newer publication time does not establish a material change or factual correctness.

## Shared CLI and API

Commands accept `--workspace /path/to/workspace` and `--business-id BUSINESS_ID`. Mutations accept JSON using `--input -` on standard input, or a JSON string as `--input`. Paths below are relative to the AURA product folder. Use the workspace's available Python interpreter.

```sh
python scripts/workspace_projects.py list --workspace /path/to/workspace --business-id example-studio
python scripts/workspace_projects.py create --workspace /path/to/workspace --business-id example-studio --input '{"name":"Funding","folder":"work/funding"}'
python scripts/workspace_projects.py show --workspace /path/to/workspace --business-id example-studio --id PROJECT_ID
python scripts/workspace_collections.py create --workspace /path/to/workspace --business-id example-studio --input '{"key":"funding-shortlist","name":"Funding shortlist","purpose":"Find eligible grants and track deadlines","project_refs":["PROJECT_ID"],"source_refs":["agency-a","agency-b"],"units":{"amount":"USD"}}'
python scripts/workspace_collections.py show --workspace /path/to/workspace --business-id example-studio --id COLLECTION_ID --search design --limit 5
python scripts/workspace_collections.py show --workspace /path/to/workspace --business-id example-studio --id COLLECTION_ID --item ITEM_ID
```

`show` prints a compact view (entries, findings with trimmed statements, latest check). Add `--full` for every field, including interface details.

Use `configure` with the current `revision` to change a collection’s name, purpose, expected `source_refs`, `project_refs`, `source_copies` or `units`. `units` says what a numeric field is in, so people see "$5,000" or "4.5 out of 5" rather than a bare number: a currency code (`USD`) or a few words (`reviews`, `out of 5`, `minutes`). The UI’s **Edit collection** changes its name, purpose and how sources are kept: `quotes` (default: a stable link plus the exact short passages that support a finding) or `full` (also a copy of the whole source). Fragile sources are copied either way. A run cannot silently shrink the configured source coverage; adjust the collection deliberately when its scope changes.

The create result returns a stable collection ID and current revision. Repeating the same create key reuses its existing collection. Before writing, read the latest revision. An apply payload looks like:

```json
{
  "revision": "REVISION_FROM_SHOW",
  "run_id": "ACTUAL_NATIVE_RUN_ID",
  "status": "complete",
  "coverage": {"expected": ["agency-a", "agency-b"], "checked": ["agency-a"], "failed": ["agency-b"]},
  "items": [{
    "id": "agency-a:grant-123",
    "title": "Example design grant",
    "summary": "A producer-authored finding, with evidence and eligibility limits.",
    "fields": {"amount": 5000, "eligibility": "Confirmed source criteria"},
    "source_refs": [{"reference":"https://example.test/grant-123", "published_at":"2026-11-01T10:00:00Z", "data_as_of":"2026-10-01T00:00:00Z", "last_checked_at":"2026-11-07T10:00:00Z"}],
    "expires_at": "2026-12-01T23:59:00Z",
    "review_after": "2026-11-14T10:00:00Z",
    "change_reason": "New eligible opportunity"
  }]
}
```

An update to an existing result keeps every field it leaves out, including `source_refs`: send only what changed. `"place": [{"ref": "<result or finding id>", "section": "<outline section id or name>"}]` places entries in the collection's outline in the same update. An outline (`{"outline": {"overview": "...", "sections": [{"name": "...", "intro": "...", "refs": ["..."]}], "note": "why it changed"}}`) is saved by `configure` or in the same `apply` as a run's results: it is the collection's readable page, so runs keep its overview and introductions current. A section sent without `refs` keeps what it holds. The outline records when its words last changed and the note given.

**One home for each thing.** A result kept in another collection is written `<collection id>/<result id>`. Placing that in an outline shows it there without a copy, and a finding names what it is mainly about the same way in `subject_refs`. Opening a result shows **What we know about it** (findings that name it) and **Also appears in** (outlines that show it).

Search, collection lists of results and save replies give you a reusable `ref`. Pass it directly to `aura_open`. From a finding, **About** opens the result. From either one, **Used in** opens files linked to it.

When an authored file depends on specific records or results, pass their IDs or result refs in `content.basis_refs` when saving the Asset. This optional list lives in `extensions.businessos.basis_refs`. Omit it to keep the links, supply the whole list to replace them, or send `[]` to clear them. Existing lineage remains intact. A project or shared folder alone does not imply a dependency.

A material result change or a correction shows linked work to check. Open the changed result for the current list. A record correction also keeps possible impacts in its change event. Review the claims in the file before deciding what to revise. AURA leaves the file and any published copies untouched.

**Kinds of findings.** A finding's `kind` (saved in `extensions.businessos.kind`) is `basics` for settled concepts and methods or `open_question` for unresolved questions, bets and forecasts; the current state needs no kind. Pages label the first two.

**How often to check it.** `"cadence": {"every": "day" | "week" | "month" | "quarter" | "year", "reason": "..."}` in `configure` or `apply` says how often the collection should be checked and why. A change keeps the earlier advice with its dates (`cadence_history`). The collection shows it above what's running, and a linked scheduled task that runs at a very different pace says so, with **Change in chat**.

**Project outlines.** A project can keep the same kind of outline over its collections: `workspace_projects.py edit --id PROJECT_ID --input '{"outline": {"overview": "...", "sections": [{"name": "...", "intro": "...", "refs": ["COLLECTION_ID"]}]}}'`. **Edit overview** on the project page (or **Arrange in sections**, before there is one) changes it by hand. The project page then leads with its collections grouped in that order, each with its findings, results and suggested check frequency, and AURA's map lists them in the same order. An update that checks no source and changes nothing material, such as a placement, isn't recorded as a check. Findings linked to the collection that are new, or whose statement, status or evidence changed since its last check, count among that check's changes; a new headline or placement does not. The collection shows its latest real check, so an older empty record never hides one.

Send it to `workspace_collections.py apply --id COLLECTION_ID --input -` with the same workspace/business flags. Despite the producer's requested complete status, this example is recorded as partial because one expected source failed. Coverage is producer-reported, not an independent verifier of factual truth. For work without a predefined source list, supply a concise `coverage.scope` and the actual checked sources. Failed/unknown coverage never becomes a successful no-change receipt. Absence from a partial scan does not close or delete an existing entry.

Retry the identical payload with the same native run ID. AURA returns its receipt without applying it twice. Reusing that run ID for different data fails clearly. Revisions prevent two producers from overwriting one another: reread and reconcile after a conflict. If a runtime does not expose a run ID, establish and retain one identity for that run before writing; do not generate a different identity for each retry. Old receipts are bounded to 500; an older unrecognized retry still needs the current revision.

Only changed meaning creates a change entry. A new `last_checked_at` alone does not reopen a dismissed result. `material_change: false` can record a producer-judged nonmaterial edit without resurfacing it. Set explicit `state: "closed"` or `"superseded"` only with a basis; `supersedes: "ITEM_ID"` links a replacement to its predecessor. Optional `order: ["ITEM_ID", "..."]` sets a curated order without inventing a universal priority score. Dated report series reject replacement of an existing installment unless `amend: true` and a change reason explicitly identify a correction.

## Findings and what keeps a collection current

`show` returns the collection's linked findings with its rows: current findings ordered by status (challenged first), counts of challenged findings and findings due for review, recently replaced findings, and any source memory (`SourceProfile` records) linked to it. A finding is an `Insight` with `extensions.businessos.collection_refs` naming the collection; `extensions.businessos.supersedes` names the finding it replaces and `extensions.businessos.review_after` says when to look again. The page shows them under **What we know**, and each opens in a readable panel with its evidence and quotes.

An apply payload may include `"upkeep": true` for a run that also rechecked findings; the collection records `last_upkeep_at` and the page shows when findings were last reviewed.

`workspace_collections.py instructions --id COLLECTION_ID` prints the run instructions a scheduled task needs. Bind the task with `workspace_projects.py bind` (`{"kind":"task","ident":"NATIVE_TASK_ID","collection":"COLLECTION_ID"}`) so the collection shows what keeps it current (`workspace_views.py running --collection COLLECTION_ID`) and the task shows where its results go. When a run records material changes, the open AURA interface rings the bell once and marks the collection until it is opened. See [keeping knowledge current](../core/policies/keeping-knowledge-current.md) for the method.

## Feedback, time and history

The result view offers Save, Mark seen, Dismiss, Snooze until tomorrow, and Correct. Seen suppresses unchanged entries from **Changes to review**, while retaining them in the current list. Dismiss hides the unchanged entry from the current list. A material change can surface it again with an explanation. Snoozing hides the entry until its chosen time; it does not create a separate notification or scheduled job. **Handled** and **All** retain access. These controls do not silently delete original evidence.

Corrections preserve the reported source value and the user's explanation. Later producer updates retain corrected fields and can flag a new source disagreement for review. A correction to one field does not hide changes to unrelated fields. UI and CLI/API use the same revision checks and persistence operations. `feedback` accepts `item_id`, `revision`, and `action: "save" | "acknowledge" | "dismiss" | "restore" | "snooze" | "correct" | "clear-correction"`; snooze uses `until`, and correct uses `correction` plus `note`.

Report time, publication time, the period described by the data, and actual last verification remain distinct. Explicit expiry makes an entry expired in current views; a review date marks it for reassessment, not automatically false. Native producers should verify relevant time-sensitive claims before important use and choose check cadence based on purpose. A routine recheck belongs in coverage/history; only a genuine recurrence or material change warrants reopening a handled AttentionItem.

Each collection is one JSON file under `attachments/BUSINESS_ID/collections/`, referenced by one canonical Asset. Rows do not each become separate permanent business records. Existing bounded local history preserves earlier file versions. The collection file keeps its 50 most recent checks; older checks, and results closed or replaced more than a year ago (unless an outline still shows them), move to yearly archive files in `collections/archive/` beside it, so a collection can grow for years without its own file growing. An archived result still opens by its identity, labelled as archived; archived results are not searched. Change receipts keep up to 250 changes, and the UI loads rows in pages with full details and check history on demand (`show --history` for the CLI). The helper permits updates of up to 2,000 rows and a 32 MB collection file. Keep larger datasets in their native tool or split them by purpose; these limits do not constrain native execution. Backups preserve the actual file; local recovery/cache retention is separate. No useful original is automatically purged.

## Seeing results as a map, chart or board

A collection can be shown as a **List** (the default), **Map**, **Chart** or **Board**, chosen with **Show as** beside the result filter. Each option appears only when the results suit it, and the choice is remembered per collection in this browser. All views use the same filter, search, details and Changes to review; they only draw the saved data.

- **Map** appears when results are places or areas. Use an `address` field and, when known, numeric `latitude` and `longitude` fields. A `rank` (or `position`) field numbers the pins, and `yours: true` marks the business itself. For territories, save an `area` field holding a GeoJSON `Polygon` or `MultiPolygon` (longitude, latitude order); for a service area, a `radius_km` or `radius_miles` field draws a circle. Optional `maps_url` and `website` fields link from the popup; otherwise **Open in Maps** searches Google Maps for the name and address.
  - **Colour by** a category (click a legend entry to hide or show it) or a number (a scale; for rank or position, green is best). **Size by** a number makes larger values bigger pins (for rank, better ranks are bigger).
  - Pins show what changed: a ring marks results new in the latest check, ▲/▼ shows a rank that moved since the previous check, and results no longer listed are faded when the view includes them.
  - Popups give the distance from your own business when one result has `yours: true`.
  - Maps with 40 or more places group nearby pins into counted clusters that separate as you zoom in.
- **Chart** compares results by any number field, with ▲/▼ for movement since the previous check. **Over time** draws the number across checks for your business and the five leading results.
- **Board** groups results into columns by any field with 2–12 distinct values, or by a `status`, `stage` or `phase` field from the first result, so a pipeline is usable from day one. Drag a card to another column, or use **Move to…** (which also creates a new stage). A move is saved as your correction, so the original value is kept and the change is labelled as yours. Ordering within a column follows the collection's own order.

**Deadline reminders.** A result's deadline is its `expires_at`. While AURA is open, the bell says once when a current result's deadline is within 14 days, unless you marked it seen or its status shows it is finished (for example Submitted, Awarded, Declined or Done). Clicking the notice opens the result. Nothing else happens automatically.

Each result keeps a short trail of its numbers (up to 26 checks; a same-day recheck with unchanged numbers adds nothing). The trail feeds the arrows and trends, and is not part of the result's meaning: it never creates a change to review.

The model that writes results should add these fields itself; it can usually find coordinates while researching. For results with only an address, the map offers **Find them on the map**. That sends the addresses to OpenStreetMap's free lookup service (Nominatim), about one a second; each address is looked up once and remembered on this computer (`place-lookups.json` in AURA's local state folder). Results that can't be placed are listed under the map.

Map imagery comes from OpenStreetMap through AURA, which keeps the areas you have viewed (refreshed weekly when online, at most about 20,000 images) so the map still shows offline. It never downloads areas ahead of time. Saved places always show, labelled with when the data was last updated.

## What's running and goal progress

A project page starts with **What's running**: one plain sentence per linked scheduled task covering when it runs, which app runs it, where its results go and how many wait for review, the goal it serves, and whether it is working (last run, failed with its reason, paused, or not yet run). It is built from saved links and the app's own task records, never written by a model. Tasks that failed or are no longer listed come first, under a note saying how many need attention. **Change in chat** starts a message about that task; changes happen through the app as usual. A workspace goal's scheduled tasks use the same sentences.

A workspace goal shows **Progress** when measurements are recorded for it: a `MetricDefinition` whose `objective_refs` includes the goal, with `MetricObservation` records holding each value, its period and `source_ref`. Connected apps (through their own connectors or MCP servers) or a scheduled task can record these from the system that actually measures the outcome, such as a booking system for new patients. The latest value shows its source and date; two or more values show a trend line.

The CLI and API return the same data, so harness users get the same facts without AURA's interface:

```sh
python scripts/workspace_views.py running --workspace /path/to/workspace --business-id example-studio --project PROJECT_ID --text
python scripts/workspace_views.py rows --workspace /path/to/workspace --business-id example-studio --id COLLECTION_ID
python scripts/workspace_views.py place --workspace /path/to/workspace --business-id example-studio --id COLLECTION_ID
python scripts/workspace_views.py progress --workspace /path/to/workspace --business-id example-studio --goal GOAL_ID
```

`running` also accepts `--goal`; without `--text` it returns JSON. `rows` returns every result in a view with its simple fields, map position, area, service radius and number trail, `place` looks up a few unplaced addresses per call, and `progress` returns a goal's measurements. API: `GET /api/running?business=…&project=…` (or `goal=…`), `GET /api/collection-view?business=…&id=…&view=…&q=…`, `POST /api/collection-view` with `action: "place"`, and `GET /api/goal-progress?business=…&goal=…`. A harness can draw its own map or chart from `rows`.

## Scheduled work

Open a scheduled task and choose **Save results to → Apply to scheduled task**. AURA writes the chosen collection instructions through the existing native scheduling path, then reads back the task to confirm them before saving its association. The scheduler continues to own execution, cadence, model, delivery and retries. A confirmed task definition does not prove its scheduler is running. User-selected native delivery remains unchanged. A task without a collection retains its ordinary native results. Tasks created from a saved agent also carry that agent’s selected context references; collections remain retrieval pointers rather than full dataset copies.

For a check on the computer’s scheduler, use the run ID supplied in the request. AURA checks for that run’s saved check before asking about missing coverage. Partial coverage stays visible. A missing check or failed follow-up needs attention. Pausing or editing the task stops further attempts under the old settings, including after a plan reset.

Use native run identities and write the collection from the scheduled producer itself. AURA does not require its UI to stay open, invent unattended timers, or claim that selecting a destination alone wires the native task. Native-only activity and arbitrary files written outside these helpers remain discoverable through normal folders/native results; their semantic associations and check coverage are not fabricated. If a native app expires a useful output, save the needed artifact or evidence snapshot deliberately before relying on a temporary reference.

Authenticated API routes:

- `GET /api/projects` lists projects; existing `POST /api/projects` creates/edits/archives them.
- `GET /api/project-resources?business=…&id=…` lists linked work. POST accepts `action: link | unlink | restore`, a project `id`, and a scoped `reference` when linking.
- `GET /api/collections?business=…` lists saved collections; `project=PROJECT_ID` narrows it. Add `id`, `q`, `view`, `offset`, `limit`, `history=1`, or `item` to retrieve a bounded view or one complete result.
- `POST /api/collections` accepts `action: create | configure | apply | feedback`; feedback uses `choice` for the result action. The fields match the CLI payloads above.
- `GET /api/project-binding?business=…&kind=task&id=…` reads a known producer relationship. Selecting a relationship is metadata, not proof of native scheduling.

Custom interfaces use these shared operations. Context references to collections are small retrieval pointers, never automatic injection of the entire dataset. Search explicitly covers saved collection text/fields; linked document bodies and unavailable native-only content are not silently treated as searched.

## Reading and continuing a collection

The first read gives a compact outline, check, review signals and headlines. Follow `next_offset` with `offset` for more results and `next_finding_offset` with `finding_offset` for more findings. In the CLI use `--offset` and `--finding-offset`. Open the exact result or finding with `show --id <collection> --item <id>` and read the full evidence before relying on it. Very large native-tool reads may return numbered fragments. Repeat the same read with `chunk` set to `next_chunk` and concatenate the fragments in order.

A partial save can leave a short `remaining` question on apply for the next session. Omission keeps it and an empty string clears it. Result updates merge `fields` by name, with each supplied value replacing that field in full. To remove a field, read the full item first and supply the desired complete fields object with `replace_fields: true` on that item. Use an empty object with the same flag to clear all fields. Explicit source lists continue to replace the previous list.

For corrections, use feedback to preserve the original report alongside the user's correction. When amending a check, use the original run ID in `amends`, a fresh run ID for the amendment, and the status of the combined check. Report each mapped source by ID or exact page. A new success resolves a previous failure on that source.
