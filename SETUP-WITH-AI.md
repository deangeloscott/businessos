# Set Up ViralTrac AURA With AI

This file is primarily for the **AI/agent doing setup**. A human should be able to give a capable agent access to the AURA folder and say:

> Read `SETUP-WITH-AI.md` and set up ViralTrac AURA for me.

The goal is simple: connect AURA to a usable organization workspace, establish the smallest truthful organization identity, prove that retrieval/persistence work, and then start real work.

Do not turn setup into a capability registry, dependency manager, questionnaire, host framework, or execution system.

If this folder contains `.aura-runtime`, it is the download for this computer and brings its own Python: use `.aura-runtime\python.exe` on Windows or `.aura-runtime/bin/python3` on macOS and Linux wherever the commands below say `python`. No system Python is needed. The person can also open AURA themselves with **Open AURA** in this folder. The download isn't code-signed yet, so Windows may show "Windows protected your PC" (More info → Run anyway) and macOS may ask for approval in Privacy & Security the first time; help them through that only for a download from the official release.

When the requested work needs a capability or account that is not available, consult the relevant part of the optional [tools, models, and services guide](docs/tools-and-services.md). Reuse existing access and preferences, consider native tools or useful combinations, and help connect the smallest suitable addition within the user's authorization. Let the first useful task confirm the connection when possible; do not add a separate test once it has done so. Missing access to one service should not stop independent work.

## Upgrading an existing installation

For an upgrade, reuse the existing organization workspace before considering initialization.

1. **Locate existing state.** From the new AURA folder, `python scripts/workspace_catalog.py --json` lists the AURA workspaces it finds on this computer and their organizations, without changing them; it works even when the old installation has been deleted. When the old installation is still there, its `scripts/workspace_status.py --json` shows which workspace it used. Ask for the location if neither settles it. Missing organizations in a newly downloaded folder do not mean the old data is gone.
2. **Preserve it.** Back up the existing workspace using the host's normal file tools before changing it; setup also keeps a verified backup in AURA's settings folder before this version saves in records an earlier one kept. Preserve any locally customized product files, and saved artifacts kept outside the workspace (including inside the old AURA folder). Keep the old installation until verification is complete. To try the new version on a copy first, run `setup.py --workspace "<copy>" --no-link --json` (step 4's command, pointed at the copy): it checks the copy without changing which workspace AURA uses. Avoid exporting `BUSINESSOS_WORKSPACE` for this, since the setting outlives the check.
3. **Reuse or move the workspace.** Reuse an external workspace in place. If organization data lives inside the old product folder, use the old installation's helper to copy and hash-verify it into a separate, non-nested workspace:

   ```bash
   python scripts/migrate_workspace.py "/path/to/separate-workspace" --no-activate --json
   ```

   Confirm the source workspace in the result. `--no-activate` preserves the old installation's workspace selection. This helper copies organizational files; release-specific data-format migrations remain separate.

4. **Connect the new product.** From the new AURA folder, select the verified workspace and an existing organization ID:

   ```bash
   python scripts/setup.py \
     --workspace "/path/to/existing-workspace" \
     --business-id <existing-business-id> \
     --json
   ```

   Omit `--organization` during this handoff so a missing organization is reported rather than initialized. Resolve an unexpected workspace or missing organization before continuing. Setup already runs doctor; repeat checks only when diagnosing a problem. Records an earlier version accepted but this one's checks reject are reported under `older_problems` and on Home; they don't block readiness or saving. Fixing them is separate work to do with the person, without labelling evidence whose origin is unknown as verified.
5. **Finish the handoff.** Update the host's existing Skill or persistent instruction if it still references the old product, using the host's native mechanism. Confirm the expected organizations remain visible and familiar memory and important saved artifacts are accessible. Check attachment in a fresh session when needed. Report the new product path, retained workspace, and verification result before retiring the old installation.

Local readiness proves AURA mechanics; it does not prove every external artifact is accessible or every future version is compatible with existing data.

## Preferred setup path

AURA now has one product-owned setup entry point:

```bash
python scripts/setup.py --organization "Organization Name" --json
```

That command is idempotent. It reuses existing configured state, initializes the organization only when needed, and runs AURA's readiness proof.

For a separate organization-owned workspace, supply the path:

```bash
python scripts/setup.py \
  --workspace /path/to/aura-workspace \
  --organization "Organization Name" \
  --json
```

When a new external workspace is explicitly selected and no profile already exists, AURA uses the existing `power_user` profile. Existing workspace/profile choices are preserved unless the caller explicitly changes them.

If setup/readiness is already configured and you only need to verify it:

```bash
python scripts/doctor.py --business-id <business-id> --json
```

## What `setup.py` owns

`setup.py` is a thin composition layer over existing AURA primitives. It may:

- resolve or configure the AURA organization workspace;
- reuse an existing exact-name organization or initialize the smallest truthful identity;
- derive a stable readable organization ID when that is mechanically safe;
- expose the bundled AURA Skill location;
- run `doctor.py` to prove readiness.

It does **not** create another setup subsystem. The existing workspace, organization initialization, retrieval, persistence, and validation helpers remain authoritative.

## What `doctor.py` proves

Doctor verifies AURA's local mechanics in the executing process. It does not verify that the host has loaded the Skill, that future sessions can locate AURA, or that the model will perform business work well. Confirm host attachment separately through the host when needed.

Readiness means more than "the files exist." The doctor checks that AURA can:

1. resolve the intended organization;
2. retrieve bounded organization context through the normal AURA entry path;
3. create a temporary canonical probe through the ordinary persistence interface;
4. read the probe back;
5. remove it cleanly;
6. validate the organization afterward; and
7. pass product/workspace validation.

The probe is temporary and must not remain as organization knowledge. Doctor does not create a Run or claim anything about business strategy, research quality, host tools, or model capability.

## Host attachment remains host-native

AURA needs both:

- **awareness** — the model knows AURA exists and when it is relevant;
- **access** — the harness can actually read/write the AURA product and organization workspace.

AURA ships a portable Skill at:

```text
skills/viraltrac-aura/
```

`setup.py` reports that source path, but it deliberately does not guess how every harness installs Skills or persistent instructions.

If the host supports Agent Skills, add AURA's personal Skill with `scripts/workspace_everywhere.py add --app <claude|codex|pi|omp|hermes|antigravity>` (the same as **AI apps → Use AURA in your AI apps everywhere**): it goes in that app's own personal skills folder, names the person's topics from workspaces that allow reading, and AURA keeps it current. Otherwise install/copy the bundled Skill using that host's normal personal/global Skill mechanism. If Skills are unavailable, use the minimal persistent instruction from `docs/attachment.md` through the host's normal instruction mechanism.

If the model is already working inside the AURA folder and the harness automatically honors project instructions such as `AGENTS.md`, `CLAUDE.md`, or `GEMINI.md`, do not add redundant configuration just to say attachment occurred.

Do not build an AURA daemon, MCP server, provider router, tool registry, or host adapter framework to solve attachment.

## Rules for the setup agent

1. **Use the setup/doctor entry points first.** Do not manually reconstruct the whole setup sequence unless the supported entry point reports a real problem.
2. **Ask only for missing truth.** An organization name is enough to initialize AURA. Do not force a large business questionnaire before useful work can begin. If the person says what the organization does, you may save it as the business description and suggest a few focus areas from `scripts/workspace_focus.py suggest` for them to confirm; see [focus](docs/focus.md).
3. **Never invent organization context.** Unknown remains unknown. Do not guess industry, services, goals, audience, claims, integrations, or other facts merely to make setup look complete.
4. **Reuse existing state.** Do not duplicate an organization because a chat or harness session is new.
5. **Keep product and organization state separate when useful.** A separate workspace is often preferable for regular use, but one-folder use remains valid and requires less setup.
6. **Use host-native capabilities normally.** AURA does not need to own the browser, shell, code runtime, connectors, MCPs, rendering, scheduling, or provider selection.
7. **Do not install unrelated software during ordinary AURA setup.** Optional tools should be considered only when they materially help the user's actual work, with normal host/user approval.
8. **Finish with real work.** Once readiness is proven, move immediately to the organization's requested outcome.

## Open the visual workspace

For a person who has not expressed a preference for chat-only use, open AURA's lightweight local workspace after readiness succeeds, using the `visual_workspace.command` returned by setup. See [the visual workspace guide](docs/visual-workspace.md). Do not make the interface a prerequisite for doing useful work.

It shows the selected organization's existing memory, files/media, Workflows, recipes, and monitoring intent. People can edit their business name and goals without learning the file structure. Other changes can be requested from the prominent AI entry point.

Prefer opening the view already connected to the agent the person is currently using, through its supported command connection or host mechanism. Do not switch the person to a different app merely because it is installed. Connect the active agent only through its actual supported command or host mechanism. AURA attachment does not grant a browser page access to an arbitrary existing chat, account, model, tools, or scheduler. Reuse host authentication; do not collect sign-in tokens, build a universal account connector, or bypass host permissions. Users may explicitly add optional API keys through Settings, kept in machine-local protected/session storage and passed to agent tools without putting their values in prompts or business files. Codex, Claude Code, Pi, OMP, Hermes, and Antigravity CLI expose native model metadata when their installed version supports it. Users can keep a compact list with favorites and provider filters. Codex also prepares project-local Skill/instruction attachment and starts/resumes saved native conversations. Workspace edits use the host’s normal permissions, enabled by default when saving a connection; global model settings are retained. Supported native connections continue exact saved conversation IDs. Native history is reread where available; Antigravity uses a labeled local display copy while retaining the full native model context. Custom commands retain the limitations described in the guide. Copying a contextual request to an existing chat remains available and is labeled as a handoff.

Keep interface layout changes with the organization workspace, outside product source. The standard interface is optional; files and normal agent use remain fully usable without it.

The view offers a short first-use connection guide, a four-area tour with an ownership/customization reminder, and a local welcome with an optional one-question conversation starter. Connection checks read workspace files and supported host metadata without model inference; provider quota and model entitlement are confirmed through actual requests. Native Codex attachment is project-local, not host-global. System/Light/Dark appearance, connection selections and small native conversation references are machine-local preferences. Native chat transcripts remain in the host. The user can ask their AI to customize an organization-owned interface copy. When using a CLI or native AI app directly, complete the normal setup and host attachment here; do not require the browser guide or an interface process.

## Small initial context, progressively learned

After setup, AURA may still know only the organization name. That is correct.

Learn more progressively from:

- explicit user answers;
- supplied files and first-party materials;
- permitted public/first-party research;
- connected tools and business systems available through the host; and
- actual work performed for the organization.

Preserve durable organizational meaning with provenance when it will materially help a future model. Do not ingest every source, tool result, temporary note, or runtime trace simply because AURA is available.

For ordinary durable create/update work, use:

```bash
python scripts/remember.py <business-id> --input <json-file>
```

The persistence interface handles mechanical identity, update, and local-reference details where they can be safely inferred. New canonical objects still name their semantic `object_type`. Specialized helpers remain appropriate when their semantics genuinely matter.

After material persistence, report only a small truthful receipt from the actual persistence result, for example:

> Saved to Oregon Tilth: competitor profiles and research report. Validation passed.

Do not create a Run, receipt object, or extra history merely to say a save occurred.

## Manual fallback only when needed

If the setup entry point identifies a real issue, the existing lower-level helpers remain available for diagnosis and repair:

```bash
python scripts/workspace_status.py
python scripts/configure_workspace.py /path/to/workspace --profile power_user
python scripts/list_businesses.py --json
python scripts/init_business.py <business-id> --name "Organization Name"
python scripts/doctor.py --business-id <business-id>
python scripts/validate_business.py <business-id> --require-context
python scripts/validate_workspace.py
```

Use those helpers to resolve the specific problem. Do not treat the fallback sequence as the normal onboarding experience.

If existing organization state must move between workspaces, use the supported migration path documented in `START-HERE.md` / `docs/operator-guide.md`; do not copy only selected folders or bypass the migration guards.

## Completion

A successful setup should let the agent tell the user, briefly:

- which organization is active;
- where its AURA workspace lives;
- whether readiness passed;
- where the bundled AURA Skill is located if host attachment still needs to be completed.

Then start the user's first real task.

The normal operating invariant remains:

**identify → retrieve little → work normally → remember what matters → measure/learn → continue**

Setup only makes the first and last mechanical edges more reliable; it does not expand AURA's role.
