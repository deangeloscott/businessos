# Shared Workspace Coordination

AURA is shared durable organizational memory and operating knowledge, not an agent runtime. One model, sequential models, harness-managed subagents, or different compatible harnesses may operate against the same business instance when they preserve canonical truth, useful provenance, business isolation, and durable continuity.

## Runtime boundary

The harness/runtime owns model selection, worker spawning, scheduling, retries, parallelism, process supervision, delivery channels, credentials, permissions, and its own private/session memory mechanisms. AURA owns durable organizational context, operational knowledge, evidence/provenance, preferences, decisions, material work history, durable handoffs, Learning, validation, and the integrity of persisted organizational state.

A `WorkRequest` is optional durable coordination memory. It does not require AURA itself to spawn another agent or act as an execution queue. A harness may perform the work in the same model/session, a later session, or another capable worker.

## Model and harness memory boundary

A model context window, conversation history, harness memory, Skill state, scratchpad, or provider-specific memory can be useful execution context. Use it when available; AURA should not force the model to reload or duplicate information it already has merely to prove that AURA was consulted.

Those memories are not the organization's portable source of continuity. Material business facts, evidence, preferences, decisions, outputs, outcomes, unresolved work, and Learning that future work may benefit from should be preserved in AURA at the appropriate durable level. Do not persist transcripts, hidden chain-of-thought, every temporary hypothesis, or every tool interaction merely because they existed in the current model context.

When current model/harness memory conflicts with current grounded AURA organizational state, do not silently let stale private memory overwrite the durable record. Resolve the conflict from current explicit user/organization information and evidence, then update durable organizational state when appropriate. Likewise, new explicit information in the current interaction may supersede stale AURA state; AURA is durable memory, not immutable memory.

The practical rule is: use host memory as working memory, use AURA as organization-owned memory, and preserve only the material meaning needed for future work.

## Operator attribution

Optional work receipts may record stable `operator_ref`, `team_ref`, and `role_ref` values when attribution or scoped preferences materially help continuity. These are context labels, not permissions or execution authority. `BUSINESSOS_OPERATOR_REF`, `BUSINESSOS_TEAM_REF`, and `BUSINESSOS_ROLE_REF` may provide workspace/session defaults; explicit arguments win where a helper accepts them.

Saved records credit the person beside the app (`person` in who made, checked or reworded them), from `BUSINESSOS_OPERATOR_REF` or the name in AURA's profile on that computer. It is optional and grants nothing.

## Multi-session behavior

Sequential shared-state use is supported: later sessions should inspect current canonical state and any relevant durable handoffs or work receipts rather than depending on another conversation's private memory.

A team may share one workspace through a folder their sync service already shares (OneDrive, Dropbox, Google Drive, iCloud, or Git). AURA builds no sync service; it makes writes safe with these primitives:

- Each record is its own file named after its ID. When two computers change one before it syncs, the service keeps a second copy; AURA uses the file named after the record and reports the copy, which `scripts/sync_conflicts.py` compares and settles without deleting.
- Expected-version guards: a collection save carries the `revision` it read and is refused if the collection changed; a record update may carry `expected_updated_at`; a file save carries the revision it was opened at (`scripts/asset_views.py` uses the same guard for edits made in an app's own artifact or page).
- Locks in `.businessos/locks` serialize writers on one computer only; across computers the guards above apply.

These guards make lost updates visible rather than impossible: a refused save is re-read and reapplied by the model, and every statement change also keeps a correction record. Beyond these, do not assume that last-writer-wins, a filesystem write, or a model's belief that it is the only worker provides safe coordination. Do not build harness-specific worker pools or schedulers into AURA merely to obtain parallel execution.
